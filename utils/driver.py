from selenium import webdriver
from selenium.webdriver.chrome.service import Service


def create_driver(driver_path: str | None = None, headless: bool = False):
    opts = webdriver.ChromeOptions()
    opts.add_experimental_option("excludeSwitches", ["enable-automation"])
    opts.add_argument("--disable-blink-features=AutomationControlled")

    if driver_path is None or driver_path == "":
        service = Service()
    else:
        service = Service(driver_path)

    if headless:
        opts.add_argument("--headless=new")

    return webdriver.Chrome(options=opts, service=service)
