from django.core.management.base import BaseCommand
from apps.search.models import Website
from apps.search.crawler import LocalNetworkCrawler


class Command(BaseCommand):
    help = 'Crawl websites in the database'

    def add_arguments(self, parser):
        parser.add_argument(
            '--website-id',
            type=int,
            help='ID of specific website to crawl'
        )
        parser.add_argument(
            '--domain',
            type=str,
            help='Domain of specific website to crawl'
        )
        parser.add_argument(
            '--max-pages',
            type=int,
            default=1000,
            help='Maximum number of pages to crawl per website (default: 1000)'
        )
        parser.add_argument(
            '--all',
            action='store_true',
            help='Crawl all websites in the database'
        )

    def handle(self, *args, **options):
        crawler = LocalNetworkCrawler()
        
        if options['website_id']:
            try:
                website = Website.objects.get(id=options['website_id'])
                self.stdout.write(f'Crawling website: {website.domain}')
                crawler.crawl_website(website.id, options['max_pages'])
                self.stdout.write(f'Finished crawling {website.domain}')
            except Website.DoesNotExist:
                self.stderr.write(f'Website with ID {options["website_id"]} not found')
                
        elif options['domain']:
            try:
                website = Website.objects.get(domain=options['domain'])
                self.stdout.write(f'Crawling website: {website.domain}')
                crawler.crawl_website(website.id, options['max_pages'])
                self.stdout.write(f'Finished crawling {website.domain}')
            except Website.DoesNotExist:
                self.stderr.write(f'Website with domain {options["domain"]} not found')
                
        elif options['all']:
            websites = Website.objects.filter(is_active=True)
            self.stdout.write(f'Crawling {websites.count()} websites...')
            
            for website in websites:
                self.stdout.write(f'Crawling: {website.domain}')
                try:
                    crawler.crawl_website(website.id, options['max_pages'])
                    self.stdout.write(f'  ✓ Finished {website.domain}')
                except Exception as e:
                    self.stderr.write(f'  ✗ Error crawling {website.domain}: {e}')
                    
        else:
            self.stderr.write('Please specify --website-id, --domain, or --all')
            
        self.stdout.write('Crawling completed')
