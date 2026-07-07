# SEO Competitor Analysis Pipeline

Crawls competitor viscometer websites, extracts SEO keywords, categorizes them, and generates English blog posts delivered by email. A parallel intelligence track deep-crawls competitor product/industry/content entities, builds a co-occurrence matrix with bilingual feature words, and emits Word competitor dossiers.

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Set environment variables

```bash
export FIRECRAWL_API_KEY="your-firecrawl-api-key"
export DEEPSEEK_API_KEY="your-deepseek-api-key"
export QQ_EMAIL_USER="your-address@qq.com"
export QQ_EMAIL_PASSWORD="your-qq-authorization-code"   # NOT your QQ login password
export QQ_EMAIL_TO="recipient@qq.com"
```

**QQ Email Authorization Code:** Go to QQ Mail → Settings → Account → POP3/SMTP Service → Enable → Generate authorization code.

### 3. Run the pipeline

Run each stage in order. Each stage pauses for your review before continuing.

```bash
python 01_crawl.py       # Crawl competitor sites → review article count
python 02_extract.py     # Extract keywords → review keywords in data/02_keywords.xlsx
python 03_categorize.py  # Categorize keywords → review categories
python 02b_entities.py   # Extract 4 entity types (product/industry/content)
python 03b_analyze.py    # Co-occurrence matrix + bilingual feature words → competitor_matrix.json
python 06_report.py      # Word competitor dossiers → reports/by_brand, reports/by_industry
python 04_generate.py    # Generate 10 blog drafts → review titles and previews
python 05_send.py        # Send blogs to your QQ email
```

## Output Files

| File | Contents |
|---|---|
| `data/01_articles.json` | Crawled viscometer articles |
| `data/02_keywords.json` | Extracted keywords per article |
| `data/02_keywords.xlsx` | Keywords in Excel (for manual review) |
| `data/03_categories.json` | Keyword categories |
| `data/04_blogs.json` | Generated blog posts |
| `data/entities.json` | Extracted product/industry/content entities |
| `data/competitor_matrix.json` | Co-occurrence matrix + bilingual feature words |
| `reports/by_brand/*.docx` | Word competitor dossiers per brand |
| `reports/by_industry/*.docx` | Word competitor dossiers per industry |
| `data/errors.log` | Errors from skipped articles or API failures |

## Competitor Sites

Rheonics, Hydramotion, Anton Paar, Sofraser, Marimex, Brookfield, Unchained Labs,
Promix, WesTech, Cambridge Viscosity, IntelliStone, and Nelson Tech. The full
seed list (merged and deduplicated) lives in `config.COMPETITOR_URLS`.

## Configuration

Edit `config.py` to change: competitor URLs, number of blogs per batch (`BLOGS_PER_BATCH`), viscometer filter keywords (`VISCOMETER_KEYWORDS`), or DeepSeek model.
