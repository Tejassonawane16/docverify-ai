# Personas

---

# Persona 1 — Applicant
**Written by:** Tejas Sonawane

## Profile
- **Name:** Arjun Mehta
- **Age:** 24
- **Role:** Applicant for the MSc Data Science, from Pune, India
- **Location:** Pune, India (applying to a university in Berlin)
- **Technical Skill Level:** High
  - Uses web and mobile apps every day
  - Scans documents with his phone
  - New to German admission rules and terminology

## Background
Arjun holds a Bachelor of Engineering in Computer Engineering and works full-time as a junior software developer. He prepares his application in the evenings, mostly on his phone and laptop.

## Goals
- Submit a complete application before the deadline
- Know quickly whether his documents are accepted or what exactly he needs to fix
- Understand how his Indian grade (CGPA 8.1/10) compares to the German requirement

## Challenges
After submitting, Arjun hears nothing for weeks. Rejections are vague ("documents incomplete") and do not say which document or why. He has to send the same documents several times by email and worries about where his passport copy ends up.

## How the System Helps
The system helps Arjun by:
- Offering one secure upload for all documents
- Showing a clear status for every document
- Giving specific feedback from the reviewer and a way to upload a corrected version
- Keeping his data in one protected place, with the right to delete it (GDPR)

## Expectations
Arjun wants simplicity and speed on any device, specific feedback instead of vague messages, and trust that his personal data is handled securely.

---

# Persona 2 — Admissions Reviewer
**Written by:** Tejas Sonawane

## Profile
- **Name:** Katrin Weber
- **Age:** 41
- **Role:** Admissions officer at the international office (9 years)
- **Location:** Berlin, Germany
- **Technical Skill Level:** Medium
  - Office software and the campus management system
  - Online institution databases
  - No programming or AI background

## Background
Katrin checks applications for six Master's programmes and is the contact person for questions about foreign degrees. In peak season she checks the same things a hundred times a day.

## Goals
- Process the application queue on time without overtime
- Make correct, consistent and defensible decisions
- Spot forged or inconsistent documents early

## Challenges
She retypes data and converts grades in spreadsheets by hand. Rules and institution information are scattered across PDFs, websites and emails. She does not trust tools that give a result without explaining why.

## How the System Helps
The system helps Katrin by:
- Prioritising the queue (lowest confidence first)
- Showing the extracted data next to the original document
- Giving a recommendation with a confidence score and the cited rule for every check
- Calculating grade conversions and expiry dates automatically
- Leaving the final decision to her, with a comment when she overrides the AI

## Expectations
Katrin values explanations over black boxes. She wants to understand and justify every decision, and she wants the final say.

---

# Persona 3 — System Administrator
**Written by:** Tejas Sonawane

## Profile
- **Name:** Daniel Hoffmann
- **Age:** 35
- **Role:** IT administrator in the university's IT department
- **Location:** Berlin, Germany
- **Technical Skill Level:** Very High
  - Linux, Docker and networking
  - Databases
  - Python and Bash scripting

## Background
Daniel runs the systems of the admissions office: user accounts, updates, backups and data protection requirements.

## Goals
- Run the system reliably with little manual effort
- Control who can access applicant data
- Keep the knowledge base current each semester and tune the AI without a developer
- Meet GDPR and the university's information security policy

## Challenges
Applications that are hard to deploy and update, that send data to unknown cloud services, or that hide their configuration in code make his work difficult. Without an audit trail he cannot investigate incidents.

## How the System Helps
The system helps Daniel by:
- Starting all services with one `docker compose up`
- Running the language model locally (Ollama) through a visible Langflow flow
- Offering role management, an audit log and a knowledge-base admin page
- Making model, threshold and top-k configurable in `.env`

## Expectations
Daniel prefers transparent, modular systems he controls. He values security, traceability and easy operation over the look of the interface.

---
