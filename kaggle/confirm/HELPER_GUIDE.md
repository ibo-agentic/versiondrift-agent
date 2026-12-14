# Helper guide: run one shard of the MiniCPM experiment on Kaggle

You are running **one fifth of the experiment** on your own free Kaggle account. It takes about **12 to 15 hours** on Kaggle's GPUs
and needs two sessions, of which the second is short. Nothing runs on your own computer.

**You need:** a Kaggle account that can use GPUs and the internet in notebooks (Kaggle asks for phone verification once), and the
three things the coordinator sends you: **(1) your shard number (1 to 5), (2) `kaggle_repo.zip`, (3) `confirm_runner.ipynb`.**

## First session

1. Sign in at kaggle.com. Go to **Datasets → New Dataset**, upload `kaggle_repo.zip`, set it to **Private**, click **Create**.
2. Go to **Code → New Notebook**. Choose **File → Import Notebook** and upload `confirm_runner.ipynb`.
3. In the right-hand panel (**Session options**) set **Accelerator = GPU T4 x2** and **Internet = On**.
4. Click **Add Input → Your Datasets** and choose the dataset from step 1.
5. In the first code cell change `SHARD_K = None` to your number, for example `SHARD_K = 3`. **Change nothing else.**
6. Click **Save Version → Save & Run All (Commit) → Save**. It now runs on its own for up to about 12 hours. You can close the
   browser and the laptop. Open **Versions** later to check.

## How to know it finished

Open the finished version. The last lines say `lane exit codes: [0, 0]` and `GPU0: x of 21 trials complete`, `GPU1: x of 21 trials complete`.
- **21 of 21 on both GPUs: you are done.** Go to "Send me the results".
- **Fewer than 21 on either GPU:** this is normal. The session stops starting new trials after 11 hours. Do the second session.

## Second session (only if some trials are missing)

1. Open your notebook. Under **Add Input** also add **Notebooks → your own notebook, latest version** (its output). Keep the dataset too.
2. Check that `SHARD_K` is still your number. **Save Version → Save & Run All (Commit)** again. It restores what is finished,
   checks it, and runs only the rest. If a third session is ever needed, repeat this and attach only the latest version's output.

## Send me the results

Open the **latest** finished version → **Output** → **Download All**. Send me that zip file (any file-sharing link is fine).
Send **only the latest one**: it already contains everything from your earlier sessions. Please send it as soon as it is done.
The runs stop themselves at **2026-12-16 23:59 IST**; anything not finished by then is lost for this study.

## If something goes wrong

- The first lines say "set SHARD_K": you forgot step 5. Set the number and run again.
- "need exactly 2 x Tesla T4": the accelerator is wrong (step 3).
- "code dataset ... old build": you uploaded the wrong zip. Ask me for the current one.
- Anything red, or "restore refused", or `crash` in the log: **do not retry. Send me a screenshot or the text.**
- You hit your weekly GPU limit before finishing: tell me how many trials were complete; I will arrange the rest.

Please do not edit any code, and do not share the zip or the outputs with anyone except me.
