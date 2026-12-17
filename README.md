# JobPack

Create an English résumé and cover letter for one job at a time. Paste a public job link or a description, check the evidence against your master résumé, then edit and download both documents as PDFs and LaTeX source.

**Runs on your computer · No AI key or account · Windows launcher included**

Developed by Shivam · [Portfolio](https://techwithshivam.in)

[Quick start](#quick-start-on-windows) · [Try the demo](#try-the-demo) · [PDF checks](#understand-the-pdf-checks) · [Privacy](#keep-your-profile-private) · [Troubleshooting](#troubleshooting)

![JobPack workspace with the Job URL and Paste description options](docs/workspace.png)

## Quick start on Windows

1. Install [Python 3.12 for Windows](https://www.python.org/downloads/windows/) using the **x64 installer** with the Python launcher.
2. Install [TeX Live](https://www.tug.org/texlive/windows.html) for PDF previews and export. The full distribution includes pdfLaTeX, Latin Modern and geometry.
3. [Download the source ZIP](https://github.com/shivam-srm/Jobpack/archive/refs/heads/main.zip) and extract it to a local folder, or clone the repository.
4. Double-click **Start.cmd**. The launcher creates a virtual environment, checks package imports and installs missing dependencies from PyPI. It uses local packages instead if you supply a compatible `wheels/` folder.
5. Visit [127.0.0.1:3000](http://127.0.0.1:3000) if the browser does not open automatically. Keep the console open while you work. Press **Ctrl+C** to stop the server.

<details>
<summary>PowerShell commands for a fresh checkout</summary>

```powershell
git clone https://github.com/shivam-srm/Jobpack.git
Set-Location Jobpack
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -I prepare.py
.\.venv\Scripts\python.exe app.py --open
```

Check the toolchain in a new PowerShell window after installing TeX Live.

```powershell
pdflatex --version
kpsewhich geometry.sty
kpsewhich lmodern.sty
kpsewhich glyphtounicode.tex
```

</details>

<details>
<summary>Linux or macOS with Python 3.12 and TeX Live installed</summary>

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py --open
```

</details>

## Try the demo

The repository includes a fictional applicant and a fictional backend opening. After setup, you can run the entire demo offline.

1. Choose **Try an example** and then **Analyze**. Compare the posting with the sample profile. The app links terms such as JWT to the source entry and flags PostgreSQL and integration testing for confirmation.
2. In **Review fit**, check eligibility and logistics separately. Choose an emphasis or keep automatic selection. You can write a personal opening for the cover letter.
3. Select **Generate documents**. Edit either tab, then choose **Build PDFs** to refresh the previews. **Regenerate** replaces only the active document with text from the current profile.
4. Select **View extracted text** to inspect reading order. Download individual files or use **Download ZIP** for the four-file bundle.
5. Choose **Save pack** to keep editable text in **My packs**. Save again after making changes.

<details>
<summary>See the editor, PDF preview, checks and downloads</summary>

![Sample résumé editor with compiled preview and evidence checks](docs/documents.png)

</details>

## Bring your own résumé

**Replace every sample detail before using the documents.** Open **Master résumé** and enter your actual contact information, education, skills, experience and projects. Write one statement per line and separate entries with a blank line.

```text
FieldNotes — Team notebook
Stack: Node.js, Express.js, MongoDB
Built REST APIs for organizing notes by field site.
Tested how the notebook handles expired invitations.
```

Use only methods, dates and results you can support. The local rules prioritize relevant skills and bullets. Project experience stays separate from employment. Review the suggested wording, especially statements of personal interest.

For a file-based starting profile, copy [sample/master.json](sample/master.json) to `private/master.json` and replace all fields. The optional `private/letters.json` can hold your own role preferences and alternative wording. See [the fictional examples](sample/letters.json). A stored passage requires its supporting bullet and entry to match. Restart after editing files. Existing browser edits take precedence over the starting profile.

## Understand the PDF checks

The compiler produces selectable, single-column PDFs. JobPack extracts their text locally and checks for section headings, contact details, reading order, page count and some common editing mistakes.

| Check | How to use it |
| --- | --- |
| Supported terms in PDF | Check that the most relevant skills from your profile survived editing and PDF extraction. |
| Supported but missing | Consider adding the corresponding verified example if it helps explain your fit. |
| Verify before adding | Review the original requirement and your own experience before changing the master. |
| Eligibility / logistics | Verify deadlines, degree timing, work authorization and location directly with the source. |

**What does the 90% target mean?** JobPack looks for recognized terms in required and preferred qualifications. When those sections are unavailable, it uses the description. If the parser recognizes ten terms and your profile supports eight, including all eight gives 100% coverage of the supported terms. The other two remain visible for review. The percentage measures vocabulary coverage only. It cannot predict an employer’s ATS ranking, a match decision or an interview.

Long edits may exceed one page. The app flags overflow and shows page one in the preview. Shorten the content and rebuild. Use `## ` for résumé sections, `** ` for titles and `- ` for bullets. The editor treats LaTeX commands as literal text.

## Keep your profile private

- The app binds to loopback and checks request hosts and origins. Keep the port private. Browser edits and saved packs live in local storage. Use the same browser profile and address each time. Clearing site data removes those edits and packs.
- Personal files and browser storage are plaintext. Use a trusted device. Keep your real data in `private/` or the local editor. The sample directory is tracked by Git.
- Analyzing a public URL sends a GET request to the posting site, including its query string. Avoid signed or secret links. The app sends no résumé or login cookies to the posting site. It checks public addresses at every redirect and verifies TLS against the host.
- Extraction uses structured job metadata and HTML. It cannot read every layout, run page scripts, sign in or bypass a paywall. For missing data, paste a description you can access and enter the company and role.
- Generation and PDF rendering run locally. User text is escaped before typesetting. Each pdfLaTeX pass has a 15-second limit and shell escape disabled. JobPack never submits an application or contacts a recruiter.

## Troubleshooting

| Symptom | Action |
| --- | --- |
| Missing `pypdfium2`, `PIL` or `lxml` | Run **Start.cmd** from the extracted folder to repair the local environment. Check internet access to PyPI on the first source installation. |
| PDF build fails | Check the TeX commands above. Remove unsupported symbols or break up long links. |
| Page blocked or job details missing | Choose **Paste description** and confirm the company, role and posting status. |
| Port 3000 is busy | Check for an existing JobPack console or another local service. |
| Saved work appears missing | Return to the original browser profile and the exact same local URL. |

## Development and verification

| File | Responsibility |
| --- | --- |
| [app.py](app.py) | Local server, request guards and document workflow |
| [postings.py](postings.py) | Public HTTPS retrieval, structured metadata and English section detection |
| [tailor.py](tailor.py) | Evidence matching, role emphasis and document selection |
| [documents.py](documents.py) | Escaped TeX, compilation, rendered previews and ZIP export |
| [review.py](review.py) | PDF readback and skill coverage |
| [static/](static/) | Browser interface, local fonts and illustrations |

Run the offline suite from the repository root. On Windows, **Setup.cmd** also runs the suite when pdfLaTeX is available.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

For optional browser tests, start the app with the sample profile, then use another terminal.

```powershell
.\.venv\Scripts\python.exe -m pip install playwright
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe tests\browser.py
```

The automated suite was run on Linux with Python 3.12 and TeX Live. Chromium checks covered desktop and mobile widths. Native Windows execution and commercial applicant tracking systems remain unverified.

Inter is bundled under the [SIL Open Font License](static/Inter-LICENSE.txt).
