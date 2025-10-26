from django.db.models import Q, Count, F
from django.db import models
from .models import WebPage, SearchIndex
from collections import defaultdict
import re
from nltk.tokenize import word_tokenize
from nltk.stem import PorterStemmer
from nltk.corpus import stopwords
import math


class LocalSearchEngine:
    """Local search engine using TF-IDF scoring"""
    
    def __init__(self):
        self.stemmer = PorterStemmer()
        try:
            self.stop_words = set(stopwords.words('english'))
        except:
            # Fallback stop words if NLTK data not available
            self.stop_words = set([
                'a', 'an', 'and', 'are', 'as', 'at', 'be', 'by', 'for', 'from',
                'has', 'he', 'in', 'is', 'it', 'its', 'of', 'on', 'that', 'the',
                'to', 'was', 'will', 'with', 'the', 'this', 'but', 'they', 'have',
                'had', 'what', 'said', 'each', 'which', 'she', 'do', 'how', 'their',
                'if', 'up', 'out', 'many', 'then', 'them', 'these', 'so', 'some',
                'her', 'would', 'make', 'like', 'into', 'him', 'time', 'has', 'two',
                'more', 'very', 'after', 'words', 'first', 'where', 'been', 'who'
            ])
    
    def search(self, query, page=1, results_per_page=10):
        """
        Search for pages matching the query
        Returns a dictionary with search results and metadata
        """
        if not query.strip():
            return {
                'items': [],
                'total_results': 0,
                'search_terms': query,
                'current_page': page,
                'total_pages': 0,
                'has_next': False,
                'has_previous': False
            }
        
        # Process query terms
        query_terms = self._process_query(query)
        
        if not query_terms:
            return {
                'items': [],
                'total_results': 0,
                'search_terms': query,
                'current_page': page,
                'total_pages': 0,
                'has_next': False,
                'has_previous': False
            }
        
        # Find matching pages
        matching_pages = self._find_matching_pages(query_terms)
        
        # Calculate scores and rank results
        scored_results = self._calculate_scores(matching_pages, query_terms)
        
        # Sort by relevance score
        scored_results.sort(key=lambda x: x['score'], reverse=True)
        
        # Pagination
        total_results = len(scored_results)
        total_pages = math.ceil(total_results / results_per_page)
        start_index = (page - 1) * results_per_page
        end_index = start_index + results_per_page
        
        paginated_results = scored_results[start_index:end_index]
        
        # Format results for template
        formatted_results = []
        for result in paginated_results:
            page_obj = result['page']
            formatted_results.append({
                'title': page_obj.title or 'Untitled',
                'link': page_obj.url,
                'snippet': self._generate_snippet(page_obj.content, query_terms),
                'displayLink': page_obj.website.domain,
                'formattedUrl': page_obj.url,
                'score': result['score']
            })
        
        return {
            'items': formatted_results,
            'total_results': total_results,
            'search_terms': query,
            'current_page': page,
            'total_pages': total_pages,
            'has_next': page < total_pages,
            'has_previous': page > 1
        }
    
    def _process_query(self, query):
        """Process search query into stemmed terms"""
        try:
            words = word_tokenize(query.lower())
        except:
            # Fallback tokenization if NLTK not available
            words = re.findall(r'\b\w+\b', query.lower())
        
        processed_terms = []
        for word in words:
            clean_word = re.sub(r'[^a-z]', '', word)
            if len(clean_word) > 2 and clean_word not in self.stop_words:
                stemmed_word = self.stemmer.stem(clean_word)
                processed_terms.append(stemmed_word)
        
        return processed_terms
    
    def _find_matching_pages(self, query_terms):
        """Find pages that contain any of the query terms"""
        if not query_terms:
            return []
        
        # Build query to find pages with any of the terms
        q_objects = Q()
        for term in query_terms:
            q_objects |= Q(search_indexes__word=term)
        
        # Get unique pages that match
        matching_pages = WebPage.objects.filter(q_objects).distinct().prefetch_related(
            'search_indexes', 'website'
        )
        
        return list(matching_pages)
    
    def _calculate_scores(self, pages, query_terms):
        """Calculate relevance scores for pages using TF-IDF"""
        if not pages:
            return []
        
        total_documents = WebPage.objects.count()
        results = []
        
        for page in pages:
            score = 0.0
            
            # Get search index entries for this page
            page_indexes = {idx.word: idx for idx in page.search_indexes.all()}
            
            # Calculate TF-IDF score for each query term
            for term in query_terms:
                if term in page_indexes:
                    index_entry = page_indexes[term]
                    
                    # Term frequency (TF)
                    tf = index_entry.frequency / max(page.word_count, 1)
                    
                    # Document frequency (DF) - number of documents containing the term
                    df = SearchIndex.objects.filter(word=term).values('page').distinct().count()
                    
                    # Inverse document frequency (IDF)
                    idf = math.log(total_documents / max(df, 1))
                    
                    # TF-IDF score
                    tf_idf = tf * idf
                    score += tf_idf
            
            # Boost score based on page factors
            score = self._apply_scoring_boosts(page, score, query_terms)
            
            if score > 0:
                results.append({
                    'page': page,
                    'score': score
                })
        
        return results
    
    def _apply_scoring_boosts(self, page, base_score, query_terms):
        """Apply various scoring boosts based on page characteristics"""
        score = base_score
        
        # Title boost - if query terms appear in title
        title_lower = page.title.lower() if page.title else ""
        for term in query_terms:
            if term in title_lower:
                score *= 1.5
        
        # URL boost - if query terms appear in URL
        url_lower = page.url.lower()
        for term in query_terms:
            if term in url_lower:
                score *= 1.2
        
        # Page rank boost (if implemented)
        if page.page_rank_score > 0:
            score *= (1 + page.page_rank_score / 10)
        
        # Recency boost - newer pages get slight boost
        from django.utils import timezone
        import datetime
        
        if page.last_crawled:
            days_old = (timezone.now() - page.last_crawled).days
            if days_old < 7:
                score *= 1.1
            elif days_old < 30:
                score *= 1.05
        
        return score
    
    def _generate_snippet(self, content, query_terms, max_length=300):
        """Generate a search result snippet highlighting query terms"""
        if not content:
            return ""
        
        content_lower = content.lower()
        
        # Find the best position to extract snippet (around first query term match)
        best_position = 0
        for term in query_terms:
            pos = content_lower.find(term)
            if pos != -1:
                best_position = max(0, pos - 100)
                break
        
        # Extract snippet
        snippet = content[best_position:best_position + max_length]
        
        # Clean up snippet
        snippet = re.sub(r'\s+', ' ', snippet).strip()
        
        # Add ellipsis if truncated
        if best_position > 0:
            snippet = "..." + snippet
        if len(content) > best_position + max_length:
            snippet = snippet + "..."
        
        # Highlight query terms (simple approach)
        for term in query_terms:
            pattern = re.compile(re.escape(term), re.IGNORECASE)
            snippet = pattern.sub(f'<strong>{term}</strong>', snippet)
        
        return snippet
    
    def get_suggestions(self, query, limit=5):
        """Get search suggestions based on indexed content"""
        if len(query) < 2:
            return []
        
        query_lower = query.lower()
        
        # Find words in search index that start with the query
        suggestions = SearchIndex.objects.filter(
            word__startswith=query_lower
        ).values('word').annotate(
            total_frequency=models.Sum('frequency')
        ).order_by('-total_frequency')[:limit]
        
        return [s['word'] for s in suggestions]
    
    def get_popular_searches(self, limit=10):
        """Get most popular search terms"""
        popular_terms = SearchIndex.objects.values('word').annotate(
            total_frequency=models.Sum('frequency'),
            page_count=models.Count('page', distinct=True)
        ).filter(
            page_count__gte=2  # Term appears in at least 2 pages
        ).order_by('-total_frequency')[:limit]
        
        return [term['word'] for term in popular_terms]
