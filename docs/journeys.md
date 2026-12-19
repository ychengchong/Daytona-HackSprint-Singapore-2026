# TrialRun | Three-minute demo

Open [TrialRun-demo.html](../demos/TrialRun-demo.html) locally in a browser, enter full screen with F11 and keep the receipt challenge visible. This is a replay of actual recorded runs. Use the live dashboard at http://127.0.0.1:8787/ for a new experiment. The replay has no provider charges.

## 0:00–0:30 · Yi Cheng

“Imagine a shopper who refuses to create an account. Here are two receipts from our test store. Both say guest, both cost S$53, and both confirm payment. Which checkout secretly created an account?”

Ask for a vote. Click **Reveal SQLite evidence**. Receipt A created one account. Receipt B created none. The demo uses a deliberately defective mock shop.

## 0:30–1:20 · Roni

Click **Explore all journeys**. Explain that the recorded comparison used a Daytona sandbox with three isolated browser sessions per version. The Qwen model on Nosana selected each click from visible controls. Show Sarah’s step 2 for the delivery charge, then step 4 for Drift. Her original S$45 item became S$53 at checkout. She changed items and paid S$47.

Click **After**. The same three shopping goals ran against the prepared guest fix. Show the database table. All three paid in each version, but the count of unwanted accounts went from three to zero.

## 1:20–2:10 · Yi Cheng

Select the local registration wall recording. James refuses to register. Show zero orders before and a verified guest purchase after. Select the long checkout recording. Alex stopped at five clicks. The shorter flow took four. These are separate live-model runs saved in the replay.

## 2:10–3:00 · Roni

Show the Nosana review below the evidence. Explain that the reviewer suggests a fix, while SQLite determines whether the purchase kept the promise. Optional live test from the dashboard: choose Silent signup, James, Local and Nosana, then **Run comparison**. This spends credits and latency varies.

“We want checkout teams to know which customers they are losing and which promises they are breaking, even when every payment succeeds.”

## Accuracy

The example results describe the saved runs. New agents can choose differently. The model is served by Nosana. Qwen Cloud remains untested. Alook is available for manual review. Only claim a review if you actually completed it. Confirm submission rules before using pre-event work.
