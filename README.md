# GLUCOLAB

## Project Overview

GLUCOLAB is a Python-based glucose data analysis application designed to import, process, analyze and visualize historical glucose sensor and insulin pump data.

The project includes two versions:

- Console Interface (CLI)
- User Interface (UI)

GLUCOLAB is an educational and exploratory software project and is not intended to provide clinical dosing recommendations or replace professional medical advice.

## Main Features

1. User profile management.
2. Glucose data import and validation.
3. Glucose pattern analysis and visualization.
4. Insulin pump and basal rate analysis.
5. Saving and loading user profiles using JSON in the console interface.
6. Automated testing and error handling.

## How to Run the Console Version

Install the required Python library:

    python -m pip install pandas

Run the following command from the repository folder:

    python "GLUCOLAB (console interface).py"

## Console Menu Options

| Option | Description |
|---|---|
| 1 | Add a user |
| 2 | Select a user |
| 3 | Change my files |
| 4 | Remove a user |
| 5 | Show saved users |
| 6 | Save |
| 7 | Load |
| 0 | Exit |

## How to Run the User Interface

Navigate to the GLUCOLAB folder:

`cd GLUCOLAB`

Install the required dependencies:

    python -m pip install -r requirements.txt

Start the application:

    python app.py

Open the following address in your browser `(faster analysis, local website only)`:

http://127.0.0.1:8000

`OR`

Open the following link `(slower analysis, public website running on a server)`:

https://gluco-lab.onrender.com/

{I recommend opening this on a computer for a better DASHBOARD view}

## User Interface Features

- Glucose sensor selection.
- Insulin pump selection.
- 12-hour or 24-hour time format.
- Sensor-only analysis.
- Sensor and pump analysis.
- Historical glucose visualization.
- Exploratory AGP-style charts.
- Basal rate analysis.
- Log sheet export.

## Save and Load

The console version uses a JSON file named `glucolab_records.json` to store user profiles, IDs, associated file paths and the selected user.

Saved profiles can be restored when the program is restarted or through the Load menu option.

## Testing

The graphical version includes automated tests in the `tests` directory.

To run the tests:

    python -m pip install pytest httpx

    python -m pytest -q

    python -X utf8 -m pytest -v

Testing covers data import, glucose analysis, pump data processing, device selection, graphical interface functionality and error handling.

Synthetic sample files should be used for testing.

  ## Testing Results
  [View Detailed Testing Results](TEST_RESULTS.md)

## Technologies Used

- Python
- Pandas
- FastAPI
- Uvicorn
- HTML
- CSS
- JavaScript
- JSON
- Pytest
- Git and GitHub

## Project Management

GitHub Issues and GitHub Projects are used to organize development tasks, track progress, and document testing.

Feature branches, commits, and pull requests are used to manage code changes.

## Individual Contribution

This project was completed individually with the instructor's approval (and help).

Developer: Mahmoud Abiad

Responsibilities:

- Project planning and organization.
- Console interface development.
- Graphical interface development.
- Data processing and analysis.
- User profile management.
- Save and load functionality.
- Software testing and debugging.
- GitHub repository management.
- Project documentation.

  
## Privacy and Medical Disclaimer

GLUCOLAB is an educational software project. It does not control insulin pumps and must not be used to make independent medical or insulin dosing decisions.

Personal patient data and identifiable medical records should not be uploaded to the GitHub repository.

You can use the data available in [Data folder](Data samples (real + generated)) 
`includes my data and AI generated ones`

Hope u like it.
     &
Thank you.-_-
