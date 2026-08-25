# UIU Student Assistant

Initial Ubuntu desktop application scaffold for UIU students.

The planned UCAM-backed modules are:

- Attendance
- Marks
- Payment

## Setup

```bash
./install.sh
./run.sh
```

The application opens the login window first. UCAM authentication is automated
with Playwright and retains its authenticated browser context for the data
services. Attendance, marks, and payment extraction remain implementation work.
