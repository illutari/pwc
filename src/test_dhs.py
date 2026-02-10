import csv
import time
import random
from playwright.sync_api import sync_playwright

# Random time delays between 700 ms - 2500 ms, to seem less like a bot
def random_time_delay_sync(min_ms: float = 700, max_ms: float = 2500):
    delay_start = time.perf_counter()    
    time.sleep(random.uniform(min_ms, max_ms) / 1000)
    delay_end = time.perf_counter() - delay_start
    print(f"  Bot delay time: {delay_end:.2f} seconds ({delay_end*1000:.0f} ms)")


def scrape_wow_data():
    """
    This Playwright script navigates to the DHS/ICE 'Worst of the Worst' arrests page,
    extracts the specified information for each person using the provided CSS selectors,
    and saves the data to a CSV file delimited by '|'.
    
    Note: Update the 'url' variable if the exact page URL differs.
    """
    url = 'https://www.dhs.gov/wow'

    data = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        #browser = p.chromium.launch(headless=False, slow_mo=1500)  # Set headless=True for background execution
        page = browser.new_page()
        page.goto(url, wait_until="networkidle")

        # Wait for at least one card to appear
        try:
            page.wait_for_selector("div.usa-card.usa-card--flag", timeout=10000)
        except:
            print("No cards found with the specified selector. Verify the URL and page structure.")
            browser.close()
            return

        # Handle potential infinite scroll to load all cards
        previous_count = 0
        while True:
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            time.sleep(3)  # Adjust delay as needed for content to load

            current_cards = page.query_selector_all("div.usa-card.usa-card--flag")
            current_count = len(current_cards)
            if current_count == previous_count:
                break  # No new cards loaded
            previous_count = current_count


        cutoff = 1
        load_more_pages = True

        print(f"Loaded page: {page.url}")

        # The big ugly loop
        while load_more_pages:

            start_time = time.perf_counter()

            # Extract data from each card
            page.wait_for_load_state('networkidle')

            dismiss_popup = page.locator('button:has-text("No Thanks")')
            if dismiss_popup.is_visible():
                dismiss_popup.click()
                print(f"Dismissed popup!")


            cards = page.query_selector_all("div.usa-card.usa-card--flag")
            # print(f"Found {len(cards)} individual cards.")

            # Go through each card (person) and gather info
            for card in cards:
                try:
                    # Country of origin from header
                    country_element = card.query_selector("header.usa-card__header")
                    country = country_element.inner_text().strip() if country_element else ""
                    # print(f"Country: {country}")

                    # Name
                    name_element = card.query_selector("div.usa-card_name")
                    name = name_element.inner_text().split('NAME:')[-1].strip() if name_element else ""
                    # print(f"Name: {name}")

                    # Crime (will need to check if says CONVICTED: OF or ARRESTED FOR:)
                    gang = ""
                    crime = ""
                    crime_element = card.query_selector_all("div.usa-card__crime")
                    for crimes in crime_element:
                        if not crimes:
                            continue
                        crime_card_info = crimes.inner_text().strip() if crimes else ""
                        if crime_card_info.__contains__("CONVICTED OF:"):
                            crime = crimes.inner_text().split('CONVICTED OF:')[-1].strip()
                        elif crime_card_info.__contains__("ARRESTED FOR:"):
                            crime = crimes.inner_text().split('ARRESTED FOR:')[-1].strip()
                        elif crime_card_info.__contains__("GANG AFFILIATION:"):
                            gang = crimes.inner_text().split('GANG AFFILIATION:')[-1].strip()
                    # print(f"Crime: {crime}")
                    # print(f"Gang: {gang}")

                    # Location of arrest
                    location_element = card.query_selector("div.usa-card__location")
                    location = location_element.inner_text().split('ARRESTED:')[-1].strip() if location_element else ""
                    # print(f"Location: {location}")
                    # print("-----------------------")

                    if name:  # Only append if a name was successfully extracted
                        data.append([name, country, location, gang, crime])
                except Exception as e:
                    print(f"Error processing a card: {e}")
                    continue

            load_next_page = page.locator('span.usa-pagination__link-text').get_by_text("Next")

            elapsed = time.perf_counter() - start_time
            print(f"  Page scraping completed in {elapsed:.2f} seconds ({elapsed*1000:.0f} ms)")
            
            cutoff += 1
            if cutoff > 4:
                break

            if load_next_page.is_visible():
                load_next_page.click(timeout=30000)
                print(f"Loaded page: {page.url}")
                random_time_delay_sync() # Random time delay, to seem less like a bot
            else:
                load_more_pages = False
                break

        # outside while loop
        browser.close()

    # Save to CSV with '|' delimiter
    output_file = "wow_arrests.csv"
    with open(output_file, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, delimiter="|")
        writer.writerow(["Name:", "Country of Origin:", "Arrest Location:", "Gang Affilation:", "Crime (Arrested or Convicted):"])
        writer.writerows(data)

    print(f"Scraping complete. {len(data)} records saved to '{output_file}'.")

if __name__ == "__main__":
    scrape_wow_data()