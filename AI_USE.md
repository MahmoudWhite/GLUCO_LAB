
# AI tools (Chats access)

## Claude AI: 

My chat history:

https://claude.ai/share/5324304d-9e60-47a6-8664-7968fc998222

https://claude.ai/share/4115bc9c-f153-444e-95b4-f0bf8260482a

# Tools, commands and configuration used in the GLUCOLAB project

| Tool | What it did here | Command or configuration |
|---|---|---|
| Shell and Python | Ran tests, generated files, unpacked the PEDAP zip | `python3 script.py`, `zip -rq GLUCOLAB_7_38.zip GLUCOLAB -x '*/__pycache__/*'`, `unzip`, `py_compile` |
| Playwright (Chromium) | Opened the site at phone, iPad and computer sizes and took screenshots | `viewport` 360, 390, 430 and 1440 px, `device_scale_factor` 2–3, `/api/health` mocked |
| LibreOffice (headless) | Checked how Excel and Word files look by turning them into PDF | `soffice --headless --convert-to pdf file` |
| pdftoppm | Turned those PDFs into images to look at | `pdftoppm -r 40 -png file.pdf name` |
| openpyxl | Built the Excel log sheet from a template | gold header, random header colour, merged date cells, dropdown list, freeze row 1 |
| python-docx | Made the Word file | table style "Light Grid Accent 1" |
| OpenCV and Pillow | Made and checked the QR codes and the social card | `QRCodeEncoder`, check with `QRCodeDetector` |
| pandas | Read and filtered the PEDAP dataset | `read_csv(sep='|')`, date format `%m/%d/%Y %I:%M:%S %p` |
| Claude Docs | Made the editable console-program document | one outline, then one section filled per call; Word export |
| Artifact tool | Published the history page | single HTML file, with a `/history` route in `app.py` |
| Web search and fetch | Checked the real export formats of LibreView, Dexcom and CareLink | none |
| Image reading and file delivery | Read your screenshots and sent you files | none |
| Git and VS Code | Updating the repo from your computer | `git clone`, `git init`, `git remote add origin`, `git reset origin/main`, `git lfs track "*.csv"`, `git add -A`, `git commit`, `git push`, `git revert` |
| Render | Hosts the site at gluco-lab.onrender.com | `render.yaml`, `GLUCOLAB_PUBLIC=1`, redeploys on each push |
| FastAPI | The site's backend | routes `/`, `/history`, `/social-preview.jpg`, `/api/export-log-sheet`, `/api/health` |

## ChatGPT AI:

My chat history:

https://chatgpt.com/g/g-p-6aec3e870cac8191a78e1183f6a95d90-cp1-project-mahmoud/project


## ChatGPT Tools and Capabilities Used

| AI Tool / Capability | Provider | Purpose of Use |
|---|---|---|
| ChatGPT Conversational AI | OpenAI | Python explanations, programming assistance, brainstorming, and problem-solving. |
| Code Generation | OpenAI | Assistance with Python, FastAPI, HTML, CSS, and JavaScript development. |
| Advanced Data Analysis (Code Interpreter) | OpenAI | CSV file inspection, glucose data processing, and numerical calculations. |
| Web Search | OpenAI | Researching diabetes devices, data export methods, technical documentation, and hosting platforms. |
| File Upload and Analysis | OpenAI | Reviewing CSV, ZIP, DOCX, and TXT files, project requirements, and testing results. |
| File Generation | OpenAI | Generating downloadable project files and ZIP archives of GLUCOLAB versions. |
| Image and Screenshot Analysis | OpenAI | Reviewing website interfaces, identifying errors, and troubleshooting technical problems. |
| Interactive Visualizations | OpenAI | Visualizing project development stages, application history, and testing results. |
| Voice Mode | OpenAI | Discussing Python concepts, project ideas, and programming approaches verbally. |
| ChatGPT Projects | OpenAI | Organizing project conversations, files, and development stages within a shared workspace. |

# Note:

I used AI for the following:

- extracting data from .csv files

- basal formula (a formula found in Antonoumes insulin pumps, even doctors don't know it) 

- UI front end (and designs/most of the chats are for frontend design modifications)

- How to use GitHub

- to finalize my code and check for errors

- to create fake tests 
