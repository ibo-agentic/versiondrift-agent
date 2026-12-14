# Helper guide: run two shards of the MiniCPM experiment on Kaggle

You and three other people each run **two parts ("shards") at the same time** on your own free Kaggle account. Each shard takes
about **7 to 9 hours** on Kaggle's GPUs, so both are normally finished in one go. Nothing runs on your own computer.

**You need:** a Kaggle account that can use GPUs and the internet in notebooks (Kaggle asks for phone verification once), and the
three things the coordinator sends you: **(1) your two shard numbers, (2) `kaggle_repo.zip`, (3) `confirm_runner.ipynb`.**

| Person | Shards |
|---|---|
| 1 | 1 and 2 |
| 2 | 3 and 4 |
| 3 | 5 and 6 |
| 4 | 7 and 8 |

## Set up once

1. Sign in at kaggle.com. Go to **Datasets → New Dataset**, upload `kaggle_repo.zip`, set it to **Private**, click **Create**.

## Start the first notebook (your first shard number)

2. Go to **Code → New Notebook**. Choose **File → Import Notebook** and upload `confirm_runner.ipynb`. Give it a name ending in the
   shard number, for example `minicpm shard 3`.
3. In the right-hand panel (**Session options**) set **Accelerator = GPU T4 x2** and **Internet = On**.
4. Click **Add Input → Your Datasets** and choose the dataset from step 1.
5. In the first code cell change `SHARD_K = None` to your first shard number, for example `SHARD_K = 3`. **Change nothing else
   (leave `SHARD_N = 8`).**
6. Click **Save Version → Save & Run All (Commit) → Save**. It now runs on its own, up to about 12 hours.

## Start the second notebook (your second shard number)

7. Repeat steps 2 to 6 with a **new notebook** from the **same** `confirm_runner.ipynb` and the **same** dataset, but with your
   **second** shard number, for example `SHARD_K = 4` (name it `minicpm shard 4`). Both need **GPU T4 x2** and **Internet On**.
8. **Check both are really running on a GPU.** Open each running notebook: the log near the top must list **two** lines starting with
   `GPU 0:` and `GPU 1:` (Tesla T4). If either notebook shows no GPU, or stops with "need exactly 2 x Tesla T4", or will not start
   because Kaggle says you already have a session running: **tell me at once** (do not wait). Kaggle may limit how many GPU
   sessions one account can run at the same time.

You can close the browser and the laptop. Open **Versions** later to check on them.

## How to know a shard finished

Open the finished version of each notebook. The last lines say `lane exit codes: [0, 0]` and `GPU0: x of N trials complete`,
`GPU1: x of N trials complete`.
- **x equals N on both GPUs: that shard is done.** Go to "Send me the results".
- **x is smaller than N on either GPU:** this can happen if a session ran out of time. Do the extra session below for that shard.

## Extra session (only if some trials are missing)

1. Open that notebook. Under **Add Input** also add **Notebooks → this notebook, latest version** (its output). Keep the dataset too.
2. Check that `SHARD_K` is still the right number. **Save Version → Save & Run All (Commit)**. It restores what is finished,
   checks it, and runs only the rest.

## Send me the results

For **each** of your two notebooks: open the **latest** finished version → **Output** → **Download All**. Send me both zip files
(any file-sharing link is fine) and say which shard number each is. Send only the latest version of each notebook: it already
contains everything from earlier sessions. Please send each one as soon as it is done. The runs stop themselves at
**2026-12-16 23:59 IST**; anything not finished by then is lost for this study.

## If something goes wrong

- The first lines say "set SHARD_K": you forgot step 5. Set the number and run again.
- "need exactly 2 x Tesla T4": the accelerator is wrong (step 3). Tell me if it does not fix it.
- "code dataset ... old build": you uploaded the wrong zip. Ask me for the current one.
- Anything red, or "restore refused", or `crash` in the log: **do not retry. Send me a screenshot or the text.**
- You hit your weekly GPU limit before finishing: tell me how many trials were complete; I will arrange the rest.

Please do not edit any code, and do not share the zip or the outputs with anyone except me.
