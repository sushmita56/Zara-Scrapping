from playwright.sync_api import sync_playwright
from pymongo import MongoClient
import time

with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)
    page = browser.new_page()
    page.goto("https://www.zara.com/np/en/woman-new-in-l1180.html", timeout=90000)
    
    for _ in range(10):
        page.mouse.wheel(0, 2000)
        time.sleep(2)

    page.wait_for_selector("div.product-grid-product-info", timeout=90000)

    products = page.query_selector_all("div.product-grid-product-info")

    data = []
    for product in products:
        name = product.query_selector("a").inner_text() if product.query_selector("a") else "N/A"
        price = product.query_selector("span.price-current__amount").inner_text() if product.query_selector("span.price-current__amount") else "N/A"
        link = product.query_selector("a").get_attribute("href") if product.query_selector("a") else "N/A"

        data.append({"name": name, "price": price, "link": link})

    print(f" Found {len(data)} products!")

    #  Save to MongoDB
    if data:
        client = MongoClient("mongodb://localhost:27017/")
        db = client["zara_database"]
        collection = db["products"]
        collection.insert_many(data)
        print("Inserted into MongoDB successfully!")

    browser.close()
