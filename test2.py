from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate
from openpyxl import Workbook
from scraper import scrape

load_dotenv()

# scraping the patients
patients = scrape(2) # scrape 2 pages of patients

if not patients: # check if the patients list is empty
    print("No patients scraped, nothing to summarize.")
    exit()  # exit the script if no patients were scraped

print(f"Scraped {len(patients)} patients. Now generating summaries...")
llm = ChatGroq(model="openai/gpt-oss-20b", temperature=0) # initialize the LLM with the specified model and temperature
print("LLM initialized. Generating summaries...")

# prompt dicchi
prompt = ChatPromptTemplate.from_template(
    "Write a 2-sentence summary of this patient using ONLY the data below. "
    "Start the summary with the patient's name. "
    "Do not invent anything.\n\n"
    "{name}, {age}, {gender}, {conditions}, {care_team}, {risk}"
)

chain = prompt | llm  # create a chain that first formats the prompt with the patient data and then passes it to the LLM for generating the summary

# creating the Excel file and add the header row
print("Creating Excel file and adding header row...")
wb = Workbook() # create a new Excel workbook
ws = wb.active # get the active worksheet in the workbook
print("Excel file created. Adding header row...")
ws.append(["Name", "Age", "Gender", "Summary"]) # add the header row to the worksheet with the specified column names

# Looping the scraped patients
print("Generating summaries for each patient and writing to Excel...")
for patient in patients: # loop through each patient in the scraped patients list
    result = chain.invoke({ # invoke the chain with the patient data to generate the summary
        "name": patient["Name"], # pass the patient's name to the prompt
        "age": patient["Age"], # pass the patient's age to the prompt
        "gender": patient["Gender"], # pass the patient's gender to the prompt
        "conditions": patient["Conditions"], # pass the patient's conditions to the prompt
        "care_team": patient["Care Team"], # pass the patient's care team to the prompt
        "risk": patient["Risk"],  # pass the patient's risk to the prompt
    })
    ws.append([patient["Name"], patient["Age"], patient["Gender"], result.content]) # append the patient's name, age, gender, and the generated summary to the worksheet as a new row
    print("Summary generated for:", patient["Name"]) # print the name of the patient for whom the summary was generated

print("All summaries generated. Saving to patient_summaries.xlsx...")
wb.save("patient_summaries.xlsx") # save the workbook to a file named 'patient_summaries.xlsx'
print("Excel file saved. Process completed successfully.")
print("Saved patient_summaries.xlsx")