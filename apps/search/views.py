from django.views.generic import TemplateView
from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from .search_engine import LocalSearchEngine
from .models import Website, WebPage, CrawlJob
from .crawler import LocalNetworkCrawler, add_website
import json
import ipaddress
import socket
import urllib.parse
import threading
import uuid
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed


batch_progress = {}

class BatchProcessor:
    def __init__(self, batch_id, websites):
        self.batch_id = batch_id
        self.websites = websites
        self.progress = 0
        self.status = 'Starting batch processing...'
        self.details = []
        self.completed = False
        self.failed = False
        self.start_time = timezone.now()
        self.results = {
            'added': 0,
            'failed': 0,
            'already_exists': 0,
            'crawled': 0
        }
    
    def add_detail(self, message, detail_type='info'):
        timestamp = timezone.now().strftime('%H:%M:%S')
        self.details.append({
            'timestamp': timestamp,
            'message': message,
            'type': detail_type
        })

        if len(self.details) > 50:
            self.details = self.details[-50:]
    
    def update_progress(self, progress, status):
        self.progress = min(100, max(0, progress))
        self.status = status
    
    def process(self):
        try:
            self.add_detail(f'Starting batch processing of {len(self.websites)} websites...', 'info')
            
            for i, website_input in enumerate(self.websites):
                try:
                    progress = int((i / len(self.websites)) * 80)
                    self.update_progress(progress, f'Processing {website_input}...')
                    self.add_detail(f'Processing: {website_input}', 'info')
                    
                    normalized_url = self.normalize_website_input(website_input)
                    if not normalized_url:
                        self.add_detail(f'Invalid format: {website_input}', 'error')
                        self.results['failed'] += 1
                        continue

                    if not self.ping_check(normalized_url):
                        self.add_detail(f'Ping failed: {website_input}', 'error')
                        self.results['failed'] += 1
                        continue
                    
                    website, created = add_website(normalized_url)
                    if created:
                        self.add_detail(f'Added: {website.domain}', 'success')
                        self.results['added'] += 1
                        
                        self.start_crawl(website)
                        self.results['crawled'] += 1
                    else:
                        self.add_detail(f'Already exists: {website.domain}', 'warning')
                        self.results['already_exists'] += 1
                        
                except Exception as e:
                    self.add_detail(f'Error processing {website_input}: {str(e)}', 'error')
                    self.results['failed'] += 1
            
            self.update_progress(100, 'Batch processing completed!')
            self.completed = True
            
            summary = f"Added: {self.results['added']}, Failed: {self.results['failed']}, Already existed: {self.results['already_exists']}, Crawled: {self.results['crawled']}"
            self.add_detail(f'Batch completed! {summary}', 'success')
            
        except Exception as e:
            self.add_detail(f'Batch processing failed: {str(e)}', 'error')
            self.failed = True
            self.update_progress(0, 'Batch processing failed!')
    
    def normalize_website_input(self, website_input):
        """Normalize various input formats to proper URLs"""

        website_input = website_input.strip()
        if website_input.startswith(('http://', 'https://')):
            return website_input

        try:
            ipaddress.ip_address(website_input.split(':')[0])
            if ':' in website_input:
                return f'http://{website_input}'
            else:
                return f'http://{website_input}'
        except ValueError:
            pass
        
        if ':' in website_input and not website_input.startswith(('http://', 'https://')):
            return f'http://{website_input}'
        return f'http://{website_input}'
    
    def ping_check(self, url):
        """Check if website is reachable"""
        try:
            parsed = urllib.parse.urlparse(url)
            host = parsed.hostname
            port = parsed.port or (443 if parsed.scheme == 'https' else 80)
            
            # First try a socket connection
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(5)
            result = sock.connect_ex((host, port))
            sock.close()
            
            if result == 0:
                # Try HTTP request
                try:
                    response = requests.head(url, timeout=10, allow_redirects=True)
                    return response.status_code < 500
                except:
                    return True  # Socket connection worked, assume it's a web server
            
            return False
            
        except Exception as e:
            self.add_detail(f'Ping check error for {url}: {str(e)}', 'error')
            return False
    
    def start_crawl(self, website):
        """Start crawling a website in background"""
        try:
            crawler = LocalNetworkCrawler()
            # This would normally be done asynchronously
            # For now, we'll just create a crawl job
            job = CrawlJob.objects.create(
                website=website,
                status='pending'
            )
        except Exception as e:
            self.add_detail(f'Failed to start crawl for {website.domain}: {str(e)}', 'error')


class SearchView(TemplateView):
    template_name = "search/result.html"

    def get_context_data(self, **kwargs):
        context = super(SearchView, self).get_context_data(**kwargs)
        
        query = self.request.GET.get('q', '')
        page = int(self.request.GET.get('p', 1))
        
        # Use our local search engine
        search_engine = LocalSearchEngine()
        results = search_engine.search(query, page=page, results_per_page=10)
        
        # Calculate pagination
        current_page = results['current_page']
        total_pages = results['total_pages']
        
        prev_page = current_page - 1 if current_page > 1 else 0
        next_page = current_page + 1 if current_page < total_pages else 0
        
        context.update({
            'items': results['items'],
            'total_results': results['total_results'],
            'current_page': current_page,
            'prev_page': prev_page,
            'next_page': next_page,
            'search_terms': results['search_terms'],
            'has_next': results['has_next'],
            'has_previous': results['has_previous'],
            'total_pages': total_pages
        })

        return context


def index(request):
    """Main search page"""
    # Get some stats for the homepage
    total_pages = WebPage.objects.count()
    total_websites = Website.objects.count()
    recent_crawls = CrawlJob.objects.filter(status='completed').order_by('-completed_at')[:5]
    
    context = {
        'total_pages': total_pages,
        'total_websites': total_websites,
        'recent_crawls': recent_crawls
    }
    return render(request, 'search/index.html', context)


@staff_member_required
@login_required
def admin_dashboard(request):
    """Admin dashboard for managing crawling - requires staff/admin login"""
    websites = Website.objects.all().order_by('-last_crawled')
    recent_jobs = CrawlJob.objects.all().order_by('-created_at')[:10]
    
    context = {
        'websites': websites,
        'recent_jobs': recent_jobs,
        'title': 'Network Search Dashboard',  # For admin template
        'site_title': 'Local Network Search',
        'site_header': 'Local Network Search Administration',
    }
    return render(request, 'admin/search_dashboard.html', context)


@csrf_exempt
def discover_websites(request):
    """API endpoint to discover websites in the local network"""
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            network_range = data.get('network_range', '192.168.0.0/24')
            
            crawler = LocalNetworkCrawler()
            
            # Discover via IP scanning
            ip_sites = crawler.discover_local_websites(network_range)
            
            # Discover via DNS
            dns_sites = crawler.discover_dns_websites()
            
            # Combine and deduplicate
            all_sites = {}
            for site in ip_sites + dns_sites:
                all_sites[site['url']] = site
            
            # Add discovered sites to database
            added_count = 0
            for url, site_info in all_sites.items():
                website, created = add_website(url)
                if created:
                    added_count += 1
            
            return JsonResponse({
                'success': True,
                'discovered': len(all_sites),
                'added': added_count,
                'sites': list(all_sites.values())
            })
            
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': str(e)
            })
    
    return JsonResponse({'error': 'POST method required'})


@csrf_exempt
def start_crawl(request):
    """API endpoint to start crawling a website"""
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            website_id = data.get('website_id')
            max_pages = data.get('max_pages', 1000)
            
            crawler = LocalNetworkCrawler()
            
            # Start crawling in a separate thread (in production, use Celery)
            import threading
            crawl_thread = threading.Thread(
                target=crawler.crawl_website,
                args=(website_id, max_pages)
            )
            crawl_thread.start()
            
            return JsonResponse({
                'success': True,
                'message': 'Crawling started'
            })
            
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': str(e)
            })
    
    return JsonResponse({'error': 'POST method required'})


@csrf_exempt  
def add_website_view(request):
    """API endpoint to manually add a website"""
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            url = data.get('url')
            
            if not url:
                return JsonResponse({
                    'success': False,
                    'error': 'URL is required'
                })
            
            website, created = add_website(url)
            
            return JsonResponse({
                'success': True,
                'created': created,
                'website': {
                    'id': website.id,
                    'domain': website.domain,
                    'base_url': website.base_url
                }
            })
            
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': str(e)
            })
    
    return JsonResponse({'error': 'POST method required'})


def search_suggestions(request):
    """API endpoint for search suggestions"""
    query = request.GET.get('q', '')
    
    if len(query) < 2:
        return JsonResponse({'suggestions': []})
    
    search_engine = LocalSearchEngine()
    suggestions = search_engine.get_suggestions(query)
    
    return JsonResponse({'suggestions': suggestions})


def network_status(request):
    """API endpoint exposing high-level network and crawler status"""
    total_websites = Website.objects.count()
    total_pages = WebPage.objects.count()
    pending_jobs = CrawlJob.objects.filter(status='pending').count()
    running_jobs = CrawlJob.objects.filter(status='running').count()
    last_completed = CrawlJob.objects.filter(status='completed', completed_at__isnull=False).order_by('-completed_at').first()

    return JsonResponse({
        'network_connected': total_websites > 0,
        'websites_indexed': total_websites,
        'pages_indexed': total_pages,
        'crawler': {
            'pending': pending_jobs,
            'running': running_jobs,
            'recent_job': {
                'website': last_completed.website.domain if last_completed else None,
                'completed_at': last_completed.completed_at.isoformat() if last_completed and last_completed.completed_at else None,
                'pages_crawled': last_completed.pages_crawled if last_completed else None,
            }
        }
    })


@staff_member_required
@csrf_exempt
@require_http_methods(["POST"])
def ping_and_add_website(request):
    """API endpoint to ping and add a single website"""
    try:
        data = json.loads(request.body)
        website_input = data.get('website', '').strip()
        
        if not website_input:
            return JsonResponse({'success': False, 'error': 'Website is required'})
        
        # Normalize the input
        processor = BatchProcessor(None, [])
        normalized_url = processor.normalize_website_input(website_input)
        
        if not normalized_url:
            return JsonResponse({'success': False, 'error': 'Invalid website format'})
        
        # Ping check
        if not processor.ping_check(normalized_url):
            return JsonResponse({'success': False, 'error': 'Website is not reachable'})
        
        # Add to database
        website, created = add_website(normalized_url)
        
        if created:
            # Start crawling
            crawler = LocalNetworkCrawler()
            job = CrawlJob.objects.create(
                website=website,
                status='pending'
            )
            
            return JsonResponse({
                'success': True,
                'website_id': website.id,
                'domain': website.domain,
                'should_crawl': True,
                'message': f'Website {website.domain} added and crawl started'
            })
        else:
            return JsonResponse({
                'success': True,
                'website_id': website.id,
                'domain': website.domain,
                'should_crawl': False,
                'message': f'Website {website.domain} already exists'
            })
            
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'error': 'Invalid JSON data'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})

@staff_member_required
@csrf_exempt
@require_http_methods(["POST"])
def batch_ping_and_add(request):
    """API endpoint to batch process multiple websites"""
    try:
        data = json.loads(request.body)
        websites = data.get('websites', [])
        
        if not websites:
            return JsonResponse({'success': False, 'error': 'No websites provided'})
        
        # Generate unique batch ID
        batch_id = str(uuid.uuid4())
        
        # Create batch processor
        processor = BatchProcessor(batch_id, websites)
        batch_progress[batch_id] = processor
        
        # Start processing in background thread
        thread = threading.Thread(target=processor.process)
        thread.daemon = True
        thread.start()
        
        return JsonResponse({
            'success': True,
            'batch_id': batch_id,
            'message': f'Started batch processing of {len(websites)} websites'
        })
        
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'error': 'Invalid JSON data'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})

@staff_member_required
def batch_progress_view(request, batch_id):
    """API endpoint to get batch processing progress"""
    if batch_id not in batch_progress:
        return JsonResponse({'error': 'Batch ID not found'}, status=404)
    
    processor = batch_progress[batch_id]
    
    response_data = {
        'progress': processor.progress,
        'status': processor.status,
        'details': processor.details[-20:],  # Last 20 details
        'completed': processor.completed,
        'failed': processor.failed,
    }
    
    if processor.completed or processor.failed:
        response_data['summary'] = f"Added: {processor.results['added']}, Failed: {processor.results['failed']}, Already existed: {processor.results['already_exists']}"
        # Clean up after completion
        if batch_id in batch_progress:
            del batch_progress[batch_id]
    
    return JsonResponse(response_data)

@staff_member_required
@csrf_exempt
@require_http_methods(["POST"])
def scan_network(request):
    """API endpoint to scan network for websites"""
    try:
        data = json.loads(request.body)
        network_range = data.get('network_range', '192.168.1.0/24')
        ports = data.get('ports', [80, 443, 8080, 3000, 8000, 8888])
        
        # Validate network range
        try:
            network = ipaddress.ip_network(network_range, strict=False)
        except ValueError:
            return JsonResponse({'success': False, 'error': 'Invalid network range'})
        
        found_websites = []
        
        def scan_host(ip):
            host_websites = []
            for port in ports:
                try:
                    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    sock.settimeout(2)
                    result = sock.connect_ex((str(ip), port))
                    sock.close()
                    
                    if result == 0:
                        # Try to determine if it's a web server
                        try:
                            url = f'http://{ip}:{port}' if port != 80 else f'http://{ip}'
                            response = requests.head(url, timeout=5, allow_redirects=True)
                            if response.status_code < 500:
                                host_websites.append(url)
                        except:
                            # Assume it's a web server if port connection worked
                            url = f'http://{ip}:{port}' if port != 80 else f'http://{ip}'
                            host_websites.append(url)
                except:
                    continue
            return host_websites
        
        # Limit scanning to reasonable network sizes
        if network.num_addresses > 256:
            return JsonResponse({'success': False, 'error': 'Network range too large (max 256 addresses)'})
        
        # Use ThreadPoolExecutor for parallel scanning
        with ThreadPoolExecutor(max_workers=20) as executor:
            futures = [executor.submit(scan_host, ip) for ip in network.hosts()]
            
            for future in as_completed(futures):
                try:
                    websites = future.result()
                    found_websites.extend(websites)
                except Exception as e:
                    continue
        
        return JsonResponse({
            'success': True,
            'websites': found_websites,
            'count': len(found_websites)
        })
        
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'error': 'Invalid JSON data'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})

@staff_member_required
@csrf_exempt
@require_http_methods(["POST"])
def crawl_website_view(request, website_id):
    """API endpoint to start crawling a specific website"""
    try:
        website = Website.objects.get(id=website_id)
        
        # Create crawl job
        job = CrawlJob.objects.create(
            website=website,
            status='pending',
            started_at=timezone.now()
        )
        
        # Start crawling in background (you'd want to use Celery for production)
        def start_crawl():
            try:
                job.status = 'running'
                job.save()
                
                crawler = LocalNetworkCrawler()
                results = crawler.crawl_website(website.base_url)
                
                job.status = 'completed'
                job.pages_discovered = results.get('pages_discovered', 0)
                job.pages_crawled = results.get('pages_crawled', 0)
                job.pages_failed = results.get('pages_failed', 0)
                job.completed_at = timezone.now()
                job.save()
                
                website.last_crawled = timezone.now()
                website.save()
                
            except Exception as e:
                job.status = 'failed'
                job.completed_at = timezone.now()
                job.save()
        
        thread = threading.Thread(target=start_crawl)
        thread.daemon = True
        thread.start()
        
        return JsonResponse({
            'success': True,
            'job_id': job.id,
            'message': f'Started crawling {website.domain}'
        })
        
    except Website.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Website not found'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})

@staff_member_required
@csrf_exempt
@require_http_methods(["POST"])
def toggle_website_view(request, website_id):
    """API endpoint to toggle website active status"""
    try:
        website = Website.objects.get(id=website_id)
        website.is_active = not website.is_active
        website.save()
        
        return JsonResponse({
            'success': True,
            'is_active': website.is_active,
            'message': f'Website {website.domain} {"activated" if website.is_active else "deactivated"}'
        })
        
    except Website.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Website not found'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})

@staff_member_required
@csrf_exempt
@require_http_methods(["DELETE"])
def delete_website_view(request, website_id):
    """API endpoint to delete a website"""
    try:
        website = Website.objects.get(id=website_id)
        domain = website.domain
        website.delete()
        
        return JsonResponse({
            'success': True,
            'message': f'Website {domain} deleted successfully'
        })
        
    except Website.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Website not found'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})

@staff_member_required
@csrf_exempt
@require_http_methods(["POST"])
def bulk_crawl_view(request):
    """API endpoint to start crawling multiple websites"""
    try:
        data = json.loads(request.body)
        website_ids = data.get('website_ids', [])
        
        if not website_ids:
            return JsonResponse({'success': False, 'error': 'No websites selected'})
        
        websites = Website.objects.filter(id__in=website_ids)
        started_jobs = []
        
        for website in websites:
            job = CrawlJob.objects.create(
                website=website,
                status='pending',
                started_at=timezone.now()
            )
            started_jobs.append(job.id)
            
            # Start crawling in background
            def start_crawl(w, j):
                try:
                    j.status = 'running'
                    j.save()
                    
                    crawler = LocalNetworkCrawler()
                    results = crawler.crawl_website(w.base_url)
                    
                    j.status = 'completed'
                    j.pages_discovered = results.get('pages_discovered', 0)
                    j.pages_crawled = results.get('pages_crawled', 0)
                    j.pages_failed = results.get('pages_failed', 0)
                    j.completed_at = timezone.now()
                    j.save()
                    
                    w.last_crawled = timezone.now()
                    w.save()
                    
                except Exception as e:
                    j.status = 'failed'
                    j.completed_at = timezone.now()
                    j.save()
            
            thread = threading.Thread(target=start_crawl, args=(website, job))
            thread.daemon = True
            thread.start()
        
        return JsonResponse({
            'success': True,
            'jobs_started': len(started_jobs),
            'message': f'Started crawling {len(started_jobs)} websites'
        })
        
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'error': 'Invalid JSON data'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})
