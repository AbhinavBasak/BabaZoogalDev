# BabaZoogaldev - Local Network Search Engine

A fully-functional, privacy-focused search engine designed specifically for local networks (LAN/WLAN). Index and search websites, services, and content on your local network without sending data to external servers.

## 🌟 Features

- **🔍 Full-Text Search**: Advanced search engine with TF-IDF scoring
- **🕷️ Web Crawler**: Automatic website discovery and indexing
- **🌐 Network Scanner**: Auto-discover websites on your local network
- **📊 Admin Dashboard**: Easy-to-use interface for managing websites and crawls
- **🔒 Privacy-Focused**: All data stays on your local network
- **⚡ Fast & Lightweight**: Built with Django and optimized for performance
- **🎨 Modern UI**: Clean, dark-themed interface inspired by modern search engines
- **📱 Responsive Design**: Works on desktop, tablet, and mobile devices

## 🚀 Quick Start

### Prerequisites

- Python 3.8 or higher
- pip (Python package manager)
- 2GB RAM (minimum)
- Network access to devices you want to index

### Installation

1. **Clone or navigate to the repository:**
   ```bash
   cd /home/retro/my-internet/search-engine/BabaZoogaldev
   ```

2. **Run the setup script:**
   ```bash
   chmod +x setup.sh
   ./setup.sh
   ```

3. **Start the server:**
   ```bash
   source .venv/bin/activate
   python manage.py runserver 0.0.0.0:8000
   ```

4. **Access the search engine:**
   - Main search: http://localhost:8000/
   - Admin dashboard: http://localhost:8000/search-admin/
   - Django admin: http://localhost:8000/admin/

### Manual Installation

If the setup script doesn't work, follow these steps:

```bash
# Create and activate virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Download NLTK data
python -c "import nltk; nltk.download('punkt'); nltk.download('stopwords')"

# Setup database
python manage.py makemigrations
python manage.py migrate

# Create admin user
python manage.py createsuperuser

# Collect static files
python manage.py collectstatic --noinput

# Run server
python manage.py runserver 0.0.0.0:8000
```

## 📖 Usage Guide

### Adding Websites

#### Method 1: Admin Dashboard (Recommended)
1. Go to http://localhost:8000/search-admin/
2. Click "Add Website"
3. Enter IP address, hostname, or full URL
4. Click "Add & Crawl"

#### Method 2: Batch Add
1. Go to Admin Dashboard
2. Click "Batch Add"
3. Paste multiple websites (one per line)
4. Click "Add All"

#### Method 3: Network Scan
1. Go to Admin Dashboard
2. Click "Scan Network"
3. Enter your network range (e.g., 192.168.1.0/24)
4. Click "Scan"
5. Discovered websites will be added automatically

#### Method 4: Command Line
```bash
# Discover websites on your network
python manage.py discover_websites --network-range 192.168.1.0/24 --add-to-db

# Crawl all websites
python manage.py crawl_websites --all

# Crawl specific website
python manage.py crawl_websites --domain example.local
```

### Searching

1. Go to http://localhost:8000/
2. Enter your search query
3. Press Enter or click Search

**Search Tips:**
- Use quotes for exact phrases: `"exact phrase"`
- Use + to require words: `+required word`
- Use - to exclude words: `-unwanted word`
- Use * for wildcards: `local*`

### Managing Websites

From the Admin Dashboard, you can:
- **View all indexed websites**: See status, last crawl time, and page count
- **Start crawling**: Click the sync icon to crawl a website
- **Toggle active status**: Enable/disable websites
- **Delete websites**: Remove websites and all their pages
- **Bulk operations**: Select multiple websites and crawl them together

## 🏗️ Architecture

### Components

- **Search Engine** (`search_engine.py`): TF-IDF based search with relevance scoring
- **Crawler** (`crawler.py`): Multi-threaded web crawler with robots.txt support
- **Models** (`models.py`): Database models for websites, pages, and search index
- **Views** (`views.py`): Web interface and API endpoints
- **Admin** (`admin.py`): Admin dashboard for management

### Database Schema

- **Website**: Stores website information (domain, URL, crawl settings)
- **WebPage**: Stores individual pages (URL, title, content, metadata)
- **SearchIndex**: Full-text search index (word frequencies and positions)
- **CrawlJob**: Tracks crawling operations
- **CrawlError**: Logs crawling errors for debugging

## ⚙️ Configuration

Edit `config/settings.py` to customize:

```python
# Search settings
SEARCH_RESULTS_PER_PAGE = 10
SEARCH_MAX_PAGES = 100

# Crawler settings
CRAWLER_MAX_WORKERS = 5
CRAWLER_DELAY = 1.0  # Seconds between requests
CRAWLER_TIMEOUT = 30
CRAWLER_MAX_PAGES_PER_SITE = 1000

# Network discovery
DEFAULT_NETWORK_RANGE = "192.168.0.0/24"
DEFAULT_DISCOVERY_PORTS = [80, 8080, 8000, 3000, 443, 8443, 9090, 8888]
```

## 🌐 Network Access

To make the search engine accessible from other devices on your network:

1. **Find your IP address:**
   ```bash
   ip addr show  # Linux
   ifconfig      # macOS
   ipconfig      # Windows
   ```

2. **Start server on all interfaces:**
   ```bash
   python manage.py runserver 0.0.0.0:8000
   ```

3. **Access from other devices:**
   ```
   http://YOUR_IP_ADDRESS:8000/
   ```

4. **Configure firewall (if needed):**
   ```bash
   sudo ufw allow 8000  # Ubuntu/Debian
   ```

## 🔧 Troubleshooting

### NLTK Data Not Found
```bash
python -c "import nltk; nltk.download('punkt'); nltk.download('stopwords')"
```

### SSL Certificate Errors
The crawler automatically disables SSL verification for local networks. If you need SSL verification, edit `crawler.py`.

### Port Already in Use
```bash
# Use a different port
python manage.py runserver 0.0.0.0:8001
```

### Database Locked
```bash
# Reset database
rm db.sqlite3
python manage.py migrate
```

### Permission Denied on setup.sh
```bash
chmod +x setup.sh
```

## 📊 Performance Tips

1. **Adjust crawler workers**: Increase `CRAWLER_MAX_WORKERS` for faster crawling
2. **Optimize database**: Regularly run `python manage.py optimize_db` (custom command)
3. **Limit page count**: Set `CRAWLER_MAX_PAGES_PER_SITE` based on your needs
4. **Use pagination**: Don't load all results at once

## 🔒 Security Notes

- This is designed for **local network use only**
- Don't expose to the internet without proper security measures
- Change the `SECRET_KEY` in `settings.py` for production
- Set `DEBUG = False` for production
- Use HTTPS with proper SSL certificates if needed
- Implement authentication for public access

## 🛠️ Development

### Project Structure
```
BabaZoogaldev/
├── apps/
│   └── search/
│       ├── models.py          # Database models
│       ├── views.py           # Views and API endpoints
│       ├── crawler.py         # Web crawler
│       ├── search_engine.py   # Search engine logic
│       ├── admin.py           # Admin interface
│       ├── urls.py            # URL routing
│       └── management/
│           └── commands/      # Management commands
├── config/
│   ├── settings.py            # Django settings
│   └── urls.py                # Main URL config
├── templates/
│   ├── search/                # Search templates
│   └── admin/                 # Admin templates
├── static/
│   └── css/
│       └── global.css         # Global styles
├── manage.py                  # Django management
├── requirements.txt           # Python dependencies
└── setup.sh                   # Setup script
```

### Running Tests
```bash
python manage.py test apps.search
```

### Creating Migrations
```bash
python manage.py makemigrations
python manage.py migrate
```

## 📝 Common Use Cases

### Home Server Search
Index all services running on your home server (web apps, documentation, wikis, etc.)

### Company Intranet
Search internal company websites, portals, and documentation.

### Development Environment
Index local development servers and documentation sites.

### IoT Device Discovery
Find and index web interfaces of IoT devices on your network.

### Network Documentation
Create a searchable index of network devices and their configurations.

## 🤝 Contributing

This is a personal/internal project, but improvements are welcome!

### Areas for Improvement
- [ ] Add scheduled crawling (Celery integration)
- [ ] Implement advanced search operators
- [ ] Add file indexing (PDF, DOCX, etc.)
- [ ] Create mobile app
- [ ] Add analytics dashboard
- [ ] Implement machine learning for ranking
- [ ] Add support for authentication methods
- [ ] Create Docker container

## 📄 License

This project is provided as-is for local network use.

## 🙏 Acknowledgments

- Inspired by various open-source search engines
- Built with Django, BeautifulSoup, NLTK, and modern web technologies
- UI inspired by DuckDuckGo and modern search engines

## 📧 Support

For issues or questions:
1. Check the troubleshooting section
2. Review logs in `babazoogaldev.log`
3. Check Django admin for error details

## 🎯 Roadmap

### Version 1.1
- Scheduled crawling with Celery
- Better error handling and logging
- Performance improvements
- Docker support

### Version 1.2
- File content indexing (PDF, DOCX, etc.)
- Advanced search operators
- Search result preview
- Custom ranking algorithms

### Version 2.0
- Distributed crawling
- Machine learning for relevance
- Real-time indexing
- Analytics and insights

---

**Happy searching on your local network! 🔍**
