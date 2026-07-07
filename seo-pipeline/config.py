import os

COMPETITOR_URLS = list(dict.fromkeys([
    # 旧 5 个
    "https://rheonics.com",
    "https://www.hydramotion.com/en",
    "https://www.anton-paar.com/us-en/",
    "https://www.sofraser.com/",
    "https://www.marimex.de/en",
    # 新 18 个
    "https://www.hydramotion.com",
    "https://sys.nelsontech.com/hydramotion-inline-viscometers/",
    "https://www.brookfieldengineering.com/products/viscometers/in-line-process-viscometers",
    "https://www.unchainedlabs.com/honeybun/",
    "https://rheonics.com/",
    "https://rheonics.com/products/srv/",
    "https://www.promix-solutions.com/en/products/inline-viscometer",
    "https://www.sofraser.com/solutions/in-line-viscometer/",
    "https://www.marimex.de/en/inline-viscosimeter/viscoscope-va100",
    "https://www.marimex.de/en/branches-applications/inline-viscosimeter/chemical",
    "https://www.marimex.de/en/branches-applications/inline-viscosimeter/petrochemical",
    "https://www.marimex.de/en/branches-applications/inline-viscosimeter/food",
    "https://www.marimex.de/en/branches-applications/inline-viscosimeter/cosmetics-pharma",
    "https://westech-ind.com/product/l-vis-510/",
    "https://www.cambridgeviscosity.com/sensor-spcl372j",
    "https://intellistone-sci.com/inline-viscometer/",
    "https://www.marimex-america.com/technology-process-viscometer.php",
]))

BRAND_MAP = {
    "rheonics.com": "Rheonics",
    "hydramotion.com": "Hydramotion",
    "nelsontech.com": "Hydramotion",
    "anton-paar.com": "Anton Paar",
    "sofraser.com": "Sofraser",
    "marimex.de": "Marimex",
    "marimex-america.com": "Marimex",
    "brookfieldengineering.com": "Brookfield",
    "unchainedlabs.com": "Unchained Labs",
    "promix-solutions.com": "Promix",
    "westech-ind.com": "Westech",
    "cambridgeviscosity.com": "Cambridge Viscosity",
    "intellistone-sci.com": "IntelliStone",
}

PAGE_TYPE_PATHS = {
    "content":  ["/blog", "/news", "/application-notes", "/resources", "/knowledge"],
    "product":  ["/products", "/product"],
    "industry": ["/industries", "/markets", "/solutions", "/applications",
                 "/case-studies", "/branches"],
}

DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "sk-xxxxx")
DEEPSEEK_BASE_URL = "https://api.deepseek.com"
DEEPSEEK_MODEL = "deepseek-chat"
FIRECRAWL_API_KEY = os.getenv("FIRECRAWL_API_KEY", "")

DATAFORSEO_LOGIN = os.getenv("DATAFORSEO_LOGIN", "vincent.li@intellistone.org")
DATAFORSEO_PASSWORD = os.getenv("DATAFORSEO_PASSWORD", "d88a511a477096f2")

EMAIL_SMTP_HOST = "smtp.qq.com"
EMAIL_SMTP_PORT = 465
EMAIL_USER = os.getenv("QQ_EMAIL_USER", "xxx@qq.com")
EMAIL_PASSWORD = os.getenv("QQ_EMAIL_PASSWORD", "")  # QQ 授权码，非登录密码
EMAIL_TO = os.getenv("QQ_EMAIL_TO", "xxx@qq.com")

BLOGS_PER_BATCH = 10

VISCOMETER_KEYWORDS = [
    "viscometer", "viscosity", "rheometer", "rheology",
    "inline viscosity", "process viscosity", "viscous",
]

DATA_DIR = "data"
