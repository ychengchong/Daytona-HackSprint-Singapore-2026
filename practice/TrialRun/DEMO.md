# The 3-minute demo

## Five minutes before

1. Run `app.py` and keep its terminal open. The page opens at http://127.0.0.1:8900.
2. Click **Check the app** once to test the Wi-Fi, then reload the page to return to the start.
3. Make the browser full screen. The app picker at the top right should say **FORM Audio**.

## On stage

**0:00. The problem.**
"Last year Amazon agreed to pay 2.5 billion dollars to settle claims that it signed people up to Prime without their consent. This checkout says *No account required*. The page loads, the order goes through, every test passes. But is that sentence true?"

**0:20. Click "Check the app".** Each check takes about 25 seconds, so talk over it:
- "Daytona is running the real shop, with a real browser, in a sandbox."
- "We stop at the moment the customer chooses. A Qwen model on Nosana reads the screen and highlights the promises."
- "Now we fork that live sandbox. Same cart, same page, same database. Each copy clicks something different."

**0:50. The page turns red.** Point at the red +1.
"This customer chose guest. The receipt said guest. The database says we made them an account anyway."
"The AI didn't decide that. It only read the screen. Plain code compared the saved data."
"The newsletter promise passed, and we know that test is real, because ticking the box does add a subscriber."

**1:15. Click "Apply the fix and check again".**
"It's a one-line fix. Same page, same words." While it runs: "A broken promise can stop a release, just like a failing test. In Alook, our Promise Keeper agent runs this and posts the verdict to the team."

**1:45. The page turns green.** Choose **Loop Bikes** at the top right and click **Check Loop Bikes**.
"And it isn't built around our shop. This is a different app, with different words and a different database. We changed nothing in how TrialRun judges."

**2:15. The page turns red.**
"This rider said *No thanks*. The app signed them up for 18 dollars a month."

**2:25. Close.**
"Next: cancelled subscriptions, deleted accounts, AI agents that say they finished. Tests check that your code works. TrialRun checks that your app is telling the truth."

Only mention Alook if the agent is set up and you have seen it post a verdict.

## If the Wi-Fi fails

Click a recorded run at the bottom of the page. It is clearly labelled as recorded, so say so too.

## Questions to expect

- **Wouldn't a normal test catch this?** Only if someone thought to write it. TrialRun gets the test from what the app tells customers.
- **Did you plant the bugs?** Yes, one in each of our own demo apps. TrialRun is not told which promise is broken, or that any is.
- **What if the AI misreads the screen?** Its quote must match the screen word for word and its buttons must exist, or we drop it. It never gives the verdict.
- **Why fork instead of running the test twice?** In a fork, the choice is the only thing that differs. Two separate runs can differ in other ways.
- **What can't it see?** Anything that never reaches the database, such as an email being sent.
- **Does this matter in Singapore?** Organisations here generally need consent before collecting personal data, under the Personal Data Protection Act.
- **What did you build before today?** The demo shop and its tests. TrialRun's check, the forking, the report and Loop Bikes were built here.
