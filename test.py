from playwright.sync_api import expect, sync_playwright
import csv
import os
import re
from dotenv import load_dotenv

# our data
website_url = "https://dev.elevatecare360.ai/"
load_dotenv()
username_cred = os.getenv("ELEVATECARE_USERNAME")
password_cred = os.getenv("ELEVATECARE_PASSWORD")
if not username_cred or not password_cred:
    raise RuntimeError("Set ELEVATECARE_USERNAME and ELEVATECARE_PASSWORD in .env or the environment.")

def scrape(max_pages=2):
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True) # Set headless=False to watch what the browser does while debugging

        print("Launching browser...")
        page = browser.new_page() # going to our website

        print('Navigating to website...')
        page.goto(website_url)
        print("Navigated to the website:", page.url)

        print("Logging in...")
        print("Filling in username...")
        page.get_by_role("textbox", name="Username").fill(username_cred)  # filling in the username field with the provided username credential
        print("Filling in password...")
        page.get_by_role("textbox", name="Password").fill(password_cred)  # filling in the password field with the provided password credential
        print("Clicking the Sign In button...")
        page.get_by_role("button", name="Sign In").click()
        page.wait_for_load_state("networkidle") # waiting for the network to be idle, indicating that all network requests have completed and the page has fully loaded
        page.wait_for_timeout(5000)  # let the dashboard load fully
        print("Successfully authenticated and logged into the dashboard!")

        print("Navigating to the patient section...")
        page.get_by_role("button", name="Navigate to Patient").click() # navigating to the patient section by clicking the button with the role "button" and name "Navigate to Patient"
        page.wait_for_url("**/patient") # make sure we're really on the patient page
        page.wait_for_load_state("networkidle") # let the data API calls finish
        page.wait_for_timeout(5000) # extra time for cards to render
        print("Current URL:", page.url) # print the current URL to confirm that we are on the patient page

        patient_card = "div.MuiCard-root[role='button']" # selector for the patient card elements on the page. This will be used to locate and extract data from each patient card.
        print("Waiting for patient cards to load...")
        try:
            page.locator(patient_card).first.wait_for(state="visible", timeout=60000) # wait for the first patient card to be visible
            print("Patient cards loaded successfully.")
        except Exception as e:
            print(f"Error waiting for patient cards: {e}")

        patients = []  # patient data rakhar jonno
        page_number = 1

        print(f"Starting to scrape up to {max_pages} pages of patients...")

        while page_number <= max_pages: # loop to scrape multiple pages of patients, up to the specified max_pages
            print('Scraping page', page_number)
            total_patients = page.locator(patient_card).count() # counting the total number of patient card elements on the current page
            print(f'Found {total_patients} patients on page {page_number}') # print the number of patients found on the current page

            print('selecting all patient card elements...')
            patient_elements = page.locator(patient_card).all()  # get all patient card elements on the current page

            print(f'Extracting data from {len(patient_elements)} patient cards...') # print the number of patient cards found on the current page
            for patient in patient_elements:
                try:
                    # Extracting patient name from the card
                    name = patient.locator("header p.MuiTypography-body1").first.inner_text()  # get the first <p> element inside the header of the card

                    # Extracting patient ID from the card
                    header_text = patient.locator("header").first.inner_text()  # get the text of the header
                    match = re.search(r'ID\s*(\d+)', header_text)  # regex to find 'ID: <number>'
                    patient_id = match.group(1) # extract the number if found, else None

                    # risk
                    risk = patient.locator("header span.sb-label").first.inner_text() # get the first <span> element with class 'sb-label' inside the header of the card, which contains the risk information

                    # age
                    age_text = patient.locator("span.sb-label").filter( # filtering the span with class sb-label that has text like 'X Yrs'
                        has_text=re.compile(r"\d+\s*Yrs", re.I) # case-insensitive regex to match 'X Yrs'
                    ).first.inner_text() # getting the inner text of the first matching span
                    age = int(re.search(r"\d+", age_text).group())  # extracting the number from the age text

                    # gender
                    gender = patient.locator("span.sb-label").filter(  # filtering the span with class sb-label that has text like 'Male', 'Female', or 'Other'
                        has_text=re.compile(r"^(Male|Female|Other)$", re.I)  # case-insensitive regex to match 'Male', 'Female', or 'Other'
                    ).first.inner_text() # getting the inner text of the first matching span

                    # care team
                    care_block = patient.locator("section").filter( # filtering the section that contains the care team information
                        has_text=re.compile(r"CARE TEAM", re.I) # case-insensitive regex to match 'CARE TEAM'
                    ).first # getting the first matching section
                    members = care_block.locator("span.sb-label").all_inner_texts()  # getting all the inner texts of the spans inside the care team section

                    # conditions
                    cond_block = patient.locator("section").filter( # filtering the section that contains the conditions information
                        has_text=re.compile(r"CONDITIONS", re.I) # case-insensitive regex to match 'CONDITIONS'
                    ).first # getting the first matching section
                    conditions = cond_block.locator("span.sb-label").all_inner_texts()  # getting all the inner texts of the spans inside the conditions section

                    print(f'Scraped patient number {len(patients)+1}: {name}') # print the name of the patient being scraped

                    patients.append({
                        "Name": name or 'None', # adding the extracted patient data to the patients list as a dictionary, with default value 'None' if any field is missing
                        "ID": patient_id or 'None',
                        "Risk": risk or 'None',
                        "Age": age or 'None',
                        "Gender": gender or 'None',
                        "Care Team": ", ".join(members) or 'None', # joining the care team members into a single string separated by commas
                        "Conditions": ", ".join(conditions) or 'None' # joining the conditions into a single string separated by commas
                    })

                except Exception as e:
                    print(f"Error extracting data from a patient card: {e}") # print the error if any exception occurs while extracting data from a patient card
                    continue  # skip this patient and continue with the next one

            # go to nexrt page, or stop if there is none
            print("Checking for the next page button...")
            next_button = page.get_by_role("button", name="Go to next page") # getting the next page button by its role and name
            if next_button.count() == 0 or next_button.is_disabled(): # checking if the next page button is not present or disabled
                print("No more pages to scrape.")
                break # break the loop if there are no more pages to scrape

            first_header = page.locator(patient_card).first.locator("header") # getting the header of the first patient card on the current page to compare with the next page's first card header after clicking next
            old_id = re.search(r'ID\s*(\d+)', first_header.inner_text()).group(1) # extracting the ID of the first patient card on the current page to compare with the next page's first card ID after clicking next

            print("Clicking the next page button...")
            next_button.click()

            print("Waiting for the new page to load...")
            expect(first_header).not_to_contain_text(old_id, timeout=30000) # waiting for the first patient card's header text to change, indicating that the new page has loaded and the first card is different from the previous page's first card
            page.wait_for_load_state("networkidle") # waiting for the network to be idle, indicating that all network requests have completed and the new page has fully loaded

            print("New page loaded. Waiting for patient cards to render...")
            page.wait_for_timeout(5000)  # let the new page settle before scraping
            print("Patient cards rendered. Continuing scraping...")
            page_number = page_number + 1 # incrementing the page number to keep track of how many pages have been scraped

        browser.close()
        print('Browser closed')


    # write the data to a CSV file
        print("Writing patient data to patients_data.csv...")
        if patients: # check if there are any patients scraped before writing to CSV
            print(f"Writing {len(patients)} patients to CSV...") # print the number of patients being written to the CSV file
            with open("patients_data.csv", "w", newline="", encoding="utf-8") as file: # opening the CSV file in write mode with UTF-8 encoding to handle any special characters in the patient data
                writer = csv.DictWriter(file, fieldnames=patients[0].keys()) # creating a DictWriter object to write the patient data to the CSV file, using the keys of the first patient dictionary as the fieldnames for the CSV columns
                writer.writeheader() # writing the header row to the CSV file using the fieldnames specified in the DictWriter object
                writer.writerows(patients) # writing all the patient data to the CSV file using the writerows() method of the DictWriter object, which takes a list of dictionaries (the patients list) and writes each dictionary as a row in the CSV file
            print("Patient data has been written to patients_data.csv")
        else:
            print("No patient data to write to CSV.")
    return patients # returning the list of patients scraped from the website, which can be used for further processing or analysis if needed



scrape(3)
