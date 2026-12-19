# Zin

Practice Dutch through sentences.

Learn words in Anki and Duolingo. Practice using them here. An LLM writes 150–200
short sentences that use only the words you know. Each session shows
25 random cards.

## Setup

Node 22+.

    npm install

## Update cards

1. Export Anki words to `words.csv`. No header row: Dutch, English.
2. Export Duolingo words with `python3 scripts/Duolingo/duolingo_words.py`
   (setup in the script's docstring), then append them:
   `cat duolingo.csv >> words.csv`. Duplicates are fine.
3. Run `/build-sentences` in Claude Code.
4. `npm run build && npm run preview` to check.
5. Commit and push `main`. CI tests, builds and deploys.

## Dev

    npm run dev
    npm test

GitHub Pages source: GitHub Actions.
