import re
import json
import time
import random
from datetime import datetime
from playwright.sync_api import Playwright, sync_playwright, expect

load_more = True

# Random time delays between 500 ms - 800 ms, to seem less like a bot
# Need at least 400 ms to get info properly (can't load from dom content)
def random_time_delay_sync(min_ms: float = 500, max_ms: float = 800):
    time.sleep(random.uniform(min_ms, max_ms) / 1000)


def run(playwright: Playwright) -> None:
    # Start timer to see how long script takes
    start_time = time.perf_counter()

    browser = playwright.chromium.launch(headless=False)
    #browser = playwright.chromium.launch(headless=False, slow_mo=500) # Uncomment to see in slow motion
    context = browser.new_context()
    page = context.new_page()
    page.goto("https://suivision.xyz/account/<ACCOUNT_NAME>?tab=Activity")

    # Wait for the page to load fully (adjust selector if needed for dynamic content)
    page.wait_for_load_state("networkidle")

    # Handle pagination by clicking "Load More" if present (assuming a "Load More" button exists)
    while load_more:
        try:
            load_more_button = page.locator('button:has-text("Load More")')  # Adjust selector based on actual button text or class
            if load_more_button.is_visible():
                # Click "Load More" button
                load_more_button.click()

                # Wait for "Load More" to be visible again before continuing loop, 10 sec timeout
                page.wait_for_selector('button:has-text("Load More")', state="visible", timeout=10000) 
            else:
                break
        except:
            break  # No more "Load More" button

    # ---------------------------------------------------------------------
    # Go through the different types of supported activities
    # Get the links for each tx type so we can dig into their digests

    # Staking
    stake = page.get_by_role("link", name="Stake").all()
    stake += page.get_by_role("link", name="stake_with_pool").all()

    # Unstaking
    unstake = page.get_by_role("link", name="Unstake").all()
    unstake += page.get_by_role("link", name="withdraw_stake").all()

    # Deposits
    deposit = page.get_by_role("link", name="Supply").all() # AlphaLend deposit
    deposit += page.get_by_role("link", name="Deposit").all() # Suilend deposit
    deposit += page.get_by_role("link", name="DepositAndClaim").all() # Suilend deposit
    
    # Withdraws
    withdraw = page.get_by_role("link", name="Withdraw").all() # AlphaLend / Suilend withdraw deposit (+ interest)
    withdraw += page.get_by_role("link", name="collect_reward").all() # AlphaLend claim rewards
    withdraw += page.get_by_role("link", name="ClaimAndDeposit").all() # Suilend claim rewards
    withdraw += page.get_by_role("link", name="Claim").all() # Suilend claim rewards
    withdraw += page.get_by_role("link", name="WithdrawAndClaim").all() # Suilend withdraw deposit (+ interest)

    # End link collection
    # ---------------------------------------------------------------------
    
    good_locators = []
    all_transactions = []

    if stake != []:
        good_locators.append({"Description": "Stake", "Data": stake})

    if unstake != []:
        good_locators.append({"Description": "Unstake", "Data": unstake})

    if deposit != []:
        good_locators.append({"Description": "Deposit", "Data": deposit})

    if withdraw != []:
        good_locators.append({"Description": "Withdraw", "Data": withdraw})
    
    # Extract hrefs and store in a list
    links = []

    for linktypes in good_locators:
        for locator in linktypes["Data"]:
            href = locator.get_attribute("href")
            if href:  # Skip if no href
                link_url = "https://suivision.xyz" + href
                description = linktypes["Description"]
                
                # Create a new page (tab) in the same context
                new_page = context.new_page()
                new_page.goto(link_url)
                
                # Wait for the new page to load
                new_page.wait_for_load_state("networkidle")
                random_time_delay_sync()
                
                # Grabs timestamp of tx (+UTC), sender, receiver(s), and gas fees
                tx = link_url.split('https://suivision.xyz/txblock/')[-1]
                timestamp = new_page.locator('li:has-text("Timestamp:")').text_content().split('(')[-1].split(')')[0]
                sender = new_page.locator('li:has-text("Sender:")').text_content().split('Sender:')[-1]
                receiver = new_page.locator('li:has-text("Recipients:")').text_content().split('Recipients:')[-1]
                gas = new_page.locator('li:has-text("Total Gas Fee:")').text_content().split('Total Gas Fee:')[-1].split('(')[0] + " SUI"

                
                
                # Swtich to balance tab + Get all of the balance changes
                new_page.get_by_text("Changes", exact=True).click()
                new_page.wait_for_load_state("networkidle")
                random_time_delay_sync()
                balance_changes = new_page.locator('section:has-text("Balance Changes") td.whitespace-nowrap').all_inner_texts()

                # Switch to Events tab + Get interacted with
                new_page.get_by_text("Events (", exact=False).click()
                new_page.wait_for_load_state("networkidle")
                random_time_delay_sync()
                #interacted = new_page.locator('div:has-text("Event")').locator('tbody td').nth(1).text_content()
                #interacted = new_page.locator('div:has-text("Event")').locator('tbody tr').last().locator('td').nth(1).text_content()
                #interacted = new_page.locator('div:has-text("Event") tbody tr:last-child td').nth(1).text_content() # Last row, 2nd col of Events table (lists module, we get app from module name)

                # If there are events, grab the module name of the last one
                # If not, interacted = ""
                interacted = ""
                cells = new_page.locator('div:has-text("Event") tbody tr:last-child td')
                if cells.count() > 1:
                    text = cells.nth(1).text_content()
                    interacted = text.strip() if text else ""

                if "alpha_lending" in interacted:
                    interacted = "AlphaLend"
                elif "lending_market" in interacted:
                    interacted = "Suilend"


                print(f'Tx: {tx}')
                print(f'Timestamp: {timestamp}')
                print(f'Sender: {sender}')
                print(f'Receiver: {receiver}')
                print(f'Interacted: {interacted}')
                print(f'Gas: {gas}')
                print(f'Balance changes: {balance_changes}')

                # tx_info = {"Tx": tx, "Timestamp": timestamp, "Description": description, "Sender": sender, "Receiver": receiver, "Gas": gas, "Balance": balance_changes} # sender / receiver is pointless with lending/staking
                tx_info = {"Tx": tx, "Timestamp": timestamp, "Description": description, "Interacted": interacted, "Gas": gas, "Balance": balance_changes}
                all_transactions.append(tx_info)
                
                # Close the tab after task (optional, to free resources)
                new_page.close()


    # ---------------------
    context.close()
    browser.close()


    # Perform final data manipulations
    json_string = json.dumps(all_transactions, indent=4)

    # Sort ascending
    sorted_data = sorted(all_transactions, key=lambda x: datetime.strptime(x['Timestamp'], "%b %d, %Y %H:%M:%S +UTC"), reverse=False)

    # Output as JSON
    print(json.dumps(sorted_data, indent=4))

    # Write JSON to file
    with open("data.json", "w", encoding="utf-8") as file:
        json.dump(sorted_data, file, 
              indent=4,                # 4-space indentation
              sort_keys=True,          # optional: sort dictionary keys
              ensure_ascii=False)      # preserves non-ASCII characters (e.g., é, 你好)
        
    
    elapsed = time.perf_counter() - start_time
    print(f"\nScript completed in {elapsed:.2f} seconds ({elapsed*1000:.0f} ms)")

with sync_playwright() as playwright:
    run(playwright)
