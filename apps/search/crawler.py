import requests
import re
import json
import socket
from urllib.parse import urljoin, urlparse, urlencode
from urllib.robotparser import RobotFileParser
from bs4 import BeautifulSoup
from django.utils import timezone
from django.db import transaction
from .models import Website, WebPage, CrawlJob, CrawlError, SearchIndex
import time
import logging
from collections import defaultdict
import threading
from queue import Queue, Empty
import nltk
from nltk.corpus import stopwords
from nltk.tokenize import word_tokenize
from nltk.stem import PorterStemmer


try:
    nltk.data.find('tokenizers/punkt')
except LookupError:
    nltk.download('punkt')

try:
    nltk.data.find('corpora/stopwords')
except LookupError:
    nltk.download('stopwords')

logger = logging.getLogger(__name__)


class LocalNetworkCrawler:
    """Web crawler for local network websites"""
    
    def __init__(self, max_workers=5, delay=1.0, timeout=30):
        self.max_workers = max_workers
        self.delay = delay
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'LocalNetworkCrawler/1.0 (Local Search Engine)'
        })
        self.stemmer = PorterStemmer()
        self.stop_words = set(stopwords.words('english'))
        
    def discover_local_websites(self, network_range="192.168.0.0/24", ports=[80, 8080, 8000, 3000, 443]):
        """Discover websites in the local network"""
        discovered_sites = []
        base_ip = network_range.split('/')[0].rsplit('.', 1)[0]
        
        for i in range(1, 255):
            ip = f"{base_ip}.{i}"
            for port in ports:
                try:
                    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    sock.settimeout(2)
                    result = sock.connect_ex((ip, port))
                    sock.close()
                    
                    if result == 0:
                        protocol = 'https' if port == 443 else 'http'
                        url = f"{protocol}://{ip}:{port}" if port not in [80, 443] else f"{protocol}://{ip}"
                        
                        try:
                            response = self.session.get(url, timeout=5, verify=False)
                            if response.status_code == 200:
                                discovered_sites.append({
                                    'url': url,
                                    'ip': ip,
                                    'port': port,
                                    'title': self._extract_title(response.text)
                                })
                        except:
                            pass 
                except:
                    pass
                    
        return discovered_sites
    
    def discover_dns_websites(self, dns_server="coredns", common_names=None):
        """Discover websites using DNS queries"""
        if common_names is None:
            common_names = [
                'www', 'web', 'app', 'api', 'admin', 'portal', 'blog', 'wiki',
                'docs', 'mail', 'ftp', 'dev', 'test', 'staging', 'prod'
            ]
        
        discovered_sites = []

        for name in common_names:
            try:
                for tld in ['.local', '.lan', '.internal', '']:
                    hostname = f"{name}{tld}"
                    try:
                        ip = socket.gethostbyname(hostname)
                        for port in [80, 8080, 8000, 3000, 443]:
                            protocol = 'https' if port == 443 else 'http'
                            url = f"{protocol}://{hostname}:{port}" if port not in [80, 443] else f"{protocol}://{hostname}"
                            
                            try:
                                response = self.session.get(url, timeout=5, verify=False)
                                if response.status_code == 200:
                                    discovered_sites.append({
                                        'url': url,
                                        'hostname': hostname,
                                        'ip': ip,
                                        'port': port,
                                        'title': self._extract_title(response.text)
                                    })
                            except:
                                pass
                    except socket.gaierror:
                        pass
            except:
                pass
                
        return discovered_sites
    
    def _extract_title(self, html_content):
        """Extract title from HTML content"""
        try:
            soup = BeautifulSoup(html_content, 'html.parser')
            title_tag = soup.find('title')
            return title_tag.get_text().strip() if title_tag else "Untitled"
        except:
            return "Untitled"
    
    def crawl_website(self, website_id, max_pages=1000):
        """Crawl a specific website"""
        try:
            website = Website.objects.get(id=website_id)
        except Website.DoesNotExist:
            logger.error(f"Website with ID {website_id} not found")
            return
        
        crawl_job = CrawlJob.objects.create(
            website=website,
            status='running',
            started_at=timezone.now()
        )
        
        try:
            self._crawl_website_pages(website, crawl_job, max_pages)
            crawl_job.status = 'completed'
            crawl_job.completed_at = timezone.now()
            crawl_job.save()
            
            website.last_crawled = timezone.now()
            website.save()
            
        except Exception as e:
            crawl_job.status = 'failed'
            crawl_job.error_message = str(e)
            crawl_job.completed_at = timezone.now()
            crawl_job.save()
            logger.error(f"Failed to crawl website {website.domain}: {e}")
    
    def _crawl_website_pages(self, website, crawl_job, max_pages):
        """Crawl pages of a website using BFS"""
        visited_urls = set()
        url_queue = Queue()
        url_queue.put(website.base_url)
        pages_crawled = 0
        
        # Check robots.txt
        robots_parser = self._get_robots_parser(website.base_url)
        
        while not url_queue.empty() and pages_crawled < max_pages:
            try:
                current_url = url_queue.get(timeout=1)
            except Empty:
                break
                
            if current_url in visited_urls:
                continue
                
            visited_urls.add(current_url)
            
            try:
                # Check robots.txt compliance
                if robots_parser and not robots_parser.can_fetch('*', current_url):
                    continue
                
                # Crawl the page
                response = self.session.get(current_url, timeout=self.timeout, verify=False)
                
                if response.status_code == 200:
                    page_data = self._extract_page_data(current_url, response)
                    
                    # Save or update page
                    with transaction.atomic():
                        page, created = WebPage.objects.update_or_create(
                            url=current_url,
                            defaults={
                                'website': website,
                                'title': page_data['title'],
                                'content': page_data['content'],
                                'description': page_data['description'],
                                'keywords': page_data['keywords'],
                                'status_code': response.status_code,
                                'content_type': response.headers.get('content-type', ''),
                                'content_length': len(response.content),
                                'h1_tags': json.dumps(page_data['h1_tags']),
                                'h2_tags': json.dumps(page_data['h2_tags']),
                                'links_outbound': json.dumps(page_data['links_outbound']),
                                'links_internal': json.dumps(page_data['links_internal']),
                                'last_crawled': timezone.now()
                            }
                        )
                        
                        if not created:
                            page.crawl_count += 1
                            page.save()
                        
                        # Update search index
                        self._update_search_index(page, page_data['content'])
                    
                    pages_crawled += 1
                    crawl_job.pages_crawled = pages_crawled
                    crawl_job.save()
                    
                    # Add internal links to queue
                    for link in page_data['links_internal']:
                        if link not in visited_urls:
                            url_queue.put(link)
                
                # Respect crawl delay
                time.sleep(self.delay)
                
            except Exception as e:
                CrawlError.objects.create(
                    crawl_job=crawl_job,
                    url=current_url,
                    error_type=type(e).__name__,
                    error_message=str(e)
                )
                crawl_job.pages_failed += 1
                crawl_job.save()
                logger.warning(f"Error crawling {current_url}: {e}")
    
    def _get_robots_parser(self, base_url):
        """Get robots.txt parser for a website"""
        try:
            robots_url = urljoin(base_url, '/robots.txt')
            rp = RobotFileParser()
            rp.set_url(robots_url)
            rp.read()
            return rp
        except:
            return None
    
    def _extract_page_data(self, url, response):
        """Extract structured data from a web page"""
        soup = BeautifulSoup(response.content, 'html.parser')
        
        # Remove script and style elements
        for script in soup(["script", "style"]):
            script.decompose()
        
        # Extract basic information
        title = soup.find('title')
        title_text = title.get_text().strip() if title else ""
        
        # Extract meta description
        description_meta = soup.find('meta', attrs={'name': 'description'})
        description = description_meta.get('content', '') if description_meta else ""
        
        # Extract meta keywords
        keywords_meta = soup.find('meta', attrs={'name': 'keywords'})
        keywords = keywords_meta.get('content', '') if keywords_meta else ""
        
        # Extract text content
        content = soup.get_text()
        content = re.sub(r'\s+', ' ', content).strip()
        
        # Extract headings
        h1_tags = [h1.get_text().strip() for h1 in soup.find_all('h1')]
        h2_tags = [h2.get_text().strip() for h2 in soup.find_all('h2')]
        
        # Extract links
        links_internal = []
        links_outbound = []
        
        for link in soup.find_all('a', href=True):
            href = link['href']
            absolute_url = urljoin(url, href)
            
            if urlparse(absolute_url).netloc == urlparse(url).netloc:
                links_internal.append(absolute_url)
            else:
                links_outbound.append(absolute_url)
        
        return {
            'title': title_text,
            'content': content,
            'description': description,
            'keywords': keywords,
            'h1_tags': h1_tags,
            'h2_tags': h2_tags,
            'links_internal': list(set(links_internal)),
            'links_outbound': list(set(links_outbound))
        }
    
    def _update_search_index(self, page, content):
        """Update the search index for a page"""
        # Clear existing index for this page
        SearchIndex.objects.filter(page=page).delete()
        
        # Tokenize and process content
        words = word_tokenize(content.lower())
        word_positions = defaultdict(list)
        word_frequencies = defaultdict(int)
        
        for i, word in enumerate(words):
            # Remove non-alphabetic characters and stem
            clean_word = re.sub(r'[^a-z]', '', word)
            if len(clean_word) > 2 and clean_word not in self.stop_words:
                stemmed_word = self.stemmer.stem(clean_word)
                word_positions[stemmed_word].append(i)
                word_frequencies[stemmed_word] += 1
        
        # Create search index entries
        search_indexes = []
        for word, frequency in word_frequencies.items():
            search_indexes.append(SearchIndex(
                page=page,
                word=word,
                frequency=frequency,
                position=json.dumps(word_positions[word])
            ))
        
        # Bulk create index entries
        SearchIndex.objects.bulk_create(search_indexes, batch_size=1000)
    
    def crawl_website_comprehensive(self, base_url, max_pages=1000):
        """
        Comprehensive website crawling with directory exploration
        """
        results = {
            'pages_discovered': 0,
            'pages_crawled': 0,
            'pages_failed': 0,
            'directories_found': [],
            'common_files_found': [],
            'errors': []
        }
        
        try:
            # Get or create website object
            website, created = self.get_or_create_website(base_url)
            
            # Start crawl job
            job = CrawlJob.objects.create(
                website=website,
                status='running',
                started_at=timezone.now()
            )
            
            crawled_urls = set()
            failed_urls = set()
            url_queue = Queue()
            
            # Add base URL to queue
            url_queue.put(base_url)
            
            # Common files and directories to check
            common_paths = [
                'robots.txt', 'sitemap.xml', 'sitemap_index.xml',
                'admin', 'login', 'dashboard', 'api', 'docs', 'documentation',
                'public', 'static', 'assets', 'images', 'css', 'js',
                'wp-admin', 'wp-content', 'wp-includes',  # WordPress
                'phpmyadmin', 'phpinfo.php', 'info.php',  # PHP
                'app', 'src', 'lib', 'vendor',  # Common app directories
                'test', 'tests', 'demo', 'examples',
                '.well-known', 'favicon.ico', 'apple-touch-icon.png'
            ]
            
            # Check common paths first
            parsed_base = urlparse(base_url)
            base_host = f"{parsed_base.scheme}://{parsed_base.netloc}"
            
            for path in common_paths:
                full_url = urljoin(base_host + '/', path)
                url_queue.put(full_url)
            
            # Multi-threaded crawling
            crawl_threads = []
            for i in range(min(self.max_workers, 3)):  # Limit threads for local networks
                thread = threading.Thread(
                    target=self._crawl_worker,
                    args=(url_queue, crawled_urls, failed_urls, website, results, max_pages)
                )
                thread.daemon = True
                thread.start()
                crawl_threads.append(thread)
            
            # Wait for crawling to complete or timeout
            start_time = time.time()
            while not url_queue.empty() and (time.time() - start_time) < 300:  # 5 minute timeout
                time.sleep(1)
                
                # Check if we've reached max pages
                if results['pages_crawled'] >= max_pages:
                    break
            
            # Update job status
            job.status = 'completed'
            job.completed_at = timezone.now()
            job.pages_discovered = results['pages_discovered']
            job.pages_crawled = results['pages_crawled']
            job.pages_failed = results['pages_failed']
            job.save()
            
            # Update website
            website.last_crawled = timezone.now()
            website.save()
            
            return results
            
        except Exception as e:
            logger.error(f"Error crawling website {base_url}: {str(e)}")
            results['errors'].append(str(e))
            
            # Update job status
            if 'job' in locals():
                job.status = 'failed'
                job.completed_at = timezone.now()
                job.save()
            
            return results
    
    def _crawl_worker(self, url_queue, crawled_urls, failed_urls, website, results, max_pages):
        """Worker thread for crawling URLs"""
        while not url_queue.empty() and results['pages_crawled'] < max_pages:
            try:
                url = url_queue.get(timeout=1)
                
                if url in crawled_urls or url in failed_urls:
                    continue
                
                # Parse URL to check if it's in the same domain
                parsed_url = urlparse(url)
                parsed_base = urlparse(website.base_url)
                
                if parsed_url.netloc != parsed_base.netloc:
                    continue
                
                # Attempt to crawl the page
                success = self._crawl_single_page(url, website, url_queue, crawled_urls, results)
                
                if success:
                    crawled_urls.add(url)
                    results['pages_crawled'] += 1
                else:
                    failed_urls.add(url)
                    results['pages_failed'] += 1
                
                # Respect delay
                time.sleep(self.delay)
                
            except Empty:
                break
            except Exception as e:
                logger.error(f"Error in crawl worker: {str(e)}")
                break
    
    def _crawl_single_page(self, url, website, url_queue, crawled_urls, results):
        """Crawl a single page and extract links"""
        try:
            response = self.session.get(url, timeout=self.timeout, allow_redirects=True)
            
            # Check if it's a valid response
            if response.status_code >= 400:
                return False
            
            # Check content type
            content_type = response.headers.get('content-type', '').lower()
            if not any(ct in content_type for ct in ['text/html', 'text/plain', 'application/json', 'application/xml']):
                # Still count as discovered if it's accessible
                results['pages_discovered'] += 1
                return True
            
            # Parse HTML content
            if 'text/html' in content_type:
                soup = BeautifulSoup(response.text, 'html.parser')
                
                # Extract page information
                title = soup.find('title')
                title_text = title.get_text().strip() if title else ''
                
                # Extract meta description
                description = ''
                meta_desc = soup.find('meta', attrs={'name': 'description'})
                if meta_desc:
                    description = meta_desc.get('content', '')
                
                # Extract text content
                # Remove script and style elements
                for script in soup(["script", "style"]):
                    script.decompose()
                
                text_content = soup.get_text()
                clean_content = ' '.join(text_content.split())
                
                # Save/update the page
                page, created = WebPage.objects.get_or_create(
                    url=url,
                    defaults={
                        'website': website,
                        'title': title_text,
                        'content': clean_content,
                        'description': description,
                        'status_code': response.status_code,
                        'content_type': content_type,
                        'content_length': len(response.content)
                    }
                )
                
                if not created:
                    # Update existing page
                    page.title = title_text
                    page.content = clean_content
                    page.description = description
                    page.status_code = response.status_code
                    page.content_type = content_type
                    page.content_length = len(response.content)
                    page.last_crawled = timezone.now()
                    page.crawl_count += 1
                    page.save()
                
                # Extract and queue new links
                links = soup.find_all('a', href=True)
                for link in links:
                    href = link['href']
                    absolute_url = urljoin(url, href)
                    
                    # Skip external links, anchors, and already processed URLs
                    if (absolute_url not in crawled_urls and 
                        not absolute_url.startswith(('mailto:', 'tel:', 'javascript:', '#')) and
                        urlparse(absolute_url).netloc == urlparse(website.base_url).netloc):
                        
                        url_queue.put(absolute_url)
                        results['pages_discovered'] += 1
                
                # Look for directory patterns
                self._discover_directories(soup, url, url_queue, results)
                
            results['pages_discovered'] += 1
            return True
            
        except requests.exceptions.RequestException as e:
            logger.warning(f"Request failed for {url}: {str(e)}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error crawling {url}: {str(e)}")
            return False
    
    def _discover_directories(self, soup, current_url, url_queue, results):
        """Discover additional directories from page content"""
        try:
            # Look for common directory patterns in links
            directory_patterns = [
                r'/admin/?',
                r'/api/?',
                r'/docs?/?',
                r'/public/?',
                r'/static/?',
                r'/assets/?',
                r'/images?/?',
                r'/css/?',
                r'/js/?',
                r'/lib/?',
                r'/vendor/?',
                r'/app/?',
                r'/src/?'
            ]
            
            base_url = urljoin(current_url, '/')
            
            # Check links for directory patterns
            links = soup.find_all('a', href=True)
            for link in links:
                href = link['href']
                for pattern in directory_patterns:
                    if re.search(pattern, href):
                        full_url = urljoin(base_url, href)
                        url_queue.put(full_url)
                        if href not in results['directories_found']:
                            results['directories_found'].append(href)
            
            # Look for JavaScript or JSON that might reference API endpoints
            scripts = soup.find_all('script')
            for script in scripts:
                if script.string:
                    # Look for API endpoint patterns
                    api_patterns = re.findall(r'["\']\/api\/[^"\']*["\']', script.string)
                    for api_path in api_patterns:
                        clean_path = api_path.strip('"\'')
                        full_url = urljoin(base_url, clean_path)
                        url_queue.put(full_url)
                        results['pages_discovered'] += 1
                        
        except Exception as e:
            logger.warning(f"Error discovering directories: {str(e)}")
    
    def ping_host(self, host, port=80, timeout=5):
        """Check if a host:port is reachable"""
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(timeout)
            result = sock.connect_ex((host, port))
            sock.close()
            return result == 0
        except Exception:
            return False
    
    def validate_website_url(self, url):
        """Validate and normalize a website URL"""
        try:
            if not url.startswith(('http://', 'https://')):
                # Try to determine if it's an IP or domain
                if re.match(r'^\d+\.\d+\.\d+\.\d+', url):
                    # It's an IP address
                    if ':' in url:
                        url = f'http://{url}'
                    else:
                        url = f'http://{url}'
                else:
                    # Assume it's a domain
                    url = f'http://{url}'
            
            parsed = urlparse(url)
            if not parsed.netloc:
                return None
            
            # Try to connect to validate
            try:
                response = requests.head(url, timeout=10, allow_redirects=True)
                return response.url if response.status_code < 500 else url
            except:
                # If HEAD fails, try GET with timeout
                try:
                    response = requests.get(url, timeout=5, stream=True)
                    return response.url if response.status_code < 500 else url
                except:
                    return None
                    
        except Exception:
            return None


def add_website(url, domain=None):
    """Add a website to be crawled"""
    parsed_url = urlparse(url)
    if not domain:
        domain = parsed_url.netloc
    
    website, created = Website.objects.get_or_create(
        domain=domain,
        defaults={'base_url': url}
    )
    
    return website, created
