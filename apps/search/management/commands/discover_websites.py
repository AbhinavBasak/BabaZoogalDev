from django.core.management.base import BaseCommand
from apps.search.crawler import LocalNetworkCrawler, add_website


class Command(BaseCommand):
    help = 'Discover websites in the local network'

    def add_arguments(self, parser):
        parser.add_argument(
            '--network-range',
            type=str,
            default='192.168.0.0/24',
            help='Network range to scan (default: 192.168.0.0/24)'
        )
        parser.add_argument(
            '--ports',
            type=str,
            default='80,8080,8000,3000,443',
            help='Comma-separated list of ports to scan (default: 80,8080,8000,3000,443)'
        )
        parser.add_argument(
            '--add-to-db',
            action='store_true',
            help='Add discovered websites to the database'
        )

    def handle(self, *args, **options):
        network_range = options['network_range']
        ports = [int(p.strip()) for p in options['ports'].split(',')]
        
        self.stdout.write(f'Discovering websites in network range: {network_range}')
        self.stdout.write(f'Scanning ports: {ports}')
        
        crawler = LocalNetworkCrawler()
        
        self.stdout.write('Scanning IP addresses...')
        ip_sites = crawler.discover_local_websites(network_range, ports)
        self.stdout.write(f'Found {len(ip_sites)} sites via IP scanning')
        
        self.stdout.write('Discovering via DNS...')
        dns_sites = crawler.discover_dns_websites()
        self.stdout.write(f'Found {len(dns_sites)} sites via DNS')
        
        all_sites = {}
        for site in ip_sites + dns_sites:
            all_sites[site['url']] = site
        
        self.stdout.write(f'\nTotal unique sites discovered: {len(all_sites)}')
        
        for url, site_info in all_sites.items():
            title = site_info.get('title', 'Untitled')
            self.stdout.write(f'  - {url} ({title})')
        
        if options['add_to_db']:
            self.stdout.write('\nAdding websites to database...')
            added_count = 0
            for url, site_info in all_sites.items():
                website, created = add_website(url)
                if created:
                    added_count += 1
                    self.stdout.write(f'  Added: {website.domain}')
                else:
                    self.stdout.write(f'  Already exists: {website.domain}')
            
            self.stdout.write(f'\nAdded {added_count} new websites to database')
        else:
            self.stdout.write('\nUse --add-to-db to add these websites to the database')
