import sys
import time
from playwright.sync_api import sync_playwright
from pymongo import MongoClient, UpdateOne

ZARA_URL = "https://www.zara.com/au/en/woman-dresses-l1066.html"

MONGO_CONNECTION_STRING = "mongodb://localhost:27017/"
DATABASE_NAME = "zara_database"
COLLECTION_NAME = "products"

PRODUCT_GRID_SELECTOR = "ul.product-grid__product-list" 
PRODUCT_IMAGE_PARENT_SELECTOR = "li.product-grid-product._product"
PRODUCT_INFO_PARENT_SELECTOR = "li.product-grid-block-dynamic__product-info"
PRODUCT_IMAGE_SELECTOR = "img.media-image__image"
PRODUCT_LINK_AND_NAME_SELECTOR = "a.product-grid-product-info__name" 
PRODUCT_PRICE_SELECTOR = "span.money-amount__main"

def scrape_zara():
    """
    Main function to scrape Zara, process data, and save to MongoDB.
    This function now loops through all pages.
    """
    data = []
    page_number = 1
    
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        page = browser.new_page()
        
        try:
            while True:
                current_url = f"{ZARA_URL}?page={page_number}"
                print(f"Navigating to page {page_number}: {current_url}")
                page.goto(current_url, timeout=90000)

                # handle pop-up on the first page
                if page_number == 1:
                    print("Looking for cookie/pop-up button...")
                    try:
                        accept_button = page.get_by_role("button", name="Accept All", exact=True)
                        if not accept_button.is_visible():
                            accept_button = page.get_by_role("button", name="Accept", exact=True)
                        accept_button.click(timeout=5000)
                        print("Clicked the pop-up button.")
                        page.wait_for_timeout(1000) 
                    except Exception as e:
                        print(f"No pop-up button found or it failed (this is OK): {e}")
                
                try:
                    page.wait_for_selector(PRODUCT_GRID_SELECTOR, timeout=10000)
                except Exception:
                    print("No product grid found. Assuming this is the last page.")
                    break 

                image_elements = page.query_selector_all(PRODUCT_IMAGE_PARENT_SELECTOR)
                info_elements = page.query_selector_all(PRODUCT_INFO_PARENT_SELECTOR)

                print(f"Found {len(image_elements)} images and {len(info_elements)} info blocks.")

                if not info_elements:
                    print("No products found on this page. Reached the end.")
                    break 
                
                for product_image, product_info in zip(image_elements, info_elements):
                    try:
                        link_element = product_info.query_selector(PRODUCT_LINK_AND_NAME_SELECTOR)
                        name = link_element.inner_text() if link_element else "N/A"
                        link = link_element.get_attribute("href") if link_element else "N/A"

                        price_element = product_info.query_selector(PRODUCT_PRICE_SELECTOR)
                        price = price_element.inner_text() if price_element else "N/A"

                        image_element = product_image.query_selector(PRODUCT_IMAGE_SELECTOR)
                        image_url = image_element.get_attribute("src") if image_element else "N/A"

                        if link != "N/A": 
                            data.append({
                                "name": name.strip(), 
                                "price": price.strip(), 
                                "link": link,
                                "image_url": image_url 
                            })
                    except Exception as e:
                        print(f"Skipping one product due to error: {e}")

                print(f"Successfully extracted {len(info_elements)} products from this page.")
                print(f"Total products found so far: {len(data)}")
                
                # goto next page
                page_number += 1
                time.sleep(1)

        except Exception as e:
            print(f"An error occurred during scraping: {e}", file=sys.stderr)
            return
        
        finally:
            browser.close()
            print("Browser closed.")
            print(f"\nTotal products extracted from all pages: {len(data)}")

    if not data:
        print("No data extracted, nothing to save to MongoDB.")
        return

    try:
        client = MongoClient(MONGO_CONNECTION_STRING)
        db = client[DATABASE_NAME]
        collection = db[COLLECTION_NAME]
        
        print(f"Connecting to MongoDB and updating {COLLECTION_NAME}...")

        operations = []
        for product in data:
            operations.append(
                UpdateOne(
                    {"link": product["link"]}, 
                    {"$set": product},        
                    upsert=True               
                )
            )
        
        result = collection.bulk_write(operations)
        
        print("\n--- MongoDB Update Complete ---")
        print(f"  Inserted new: {result.upserted_count} products")
        print(f"  Updated existing: {result.modified_count} products")
        
    except Exception as e:
        print(f"An error occurred saving to MongoDB: {e}", file=sys.stderr)
    finally:
        if 'client' in locals():
            client.close()
            print("MongoDB connection closed.")


if __name__ == "__main__":
    scrape_zara()