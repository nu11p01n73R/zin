---
name: build-sentences
description: Build the Dutch sentence pool for Zin. Reads words.csv (the word list), writes 150–200 very simple Dutch sentences that use only known words to public/sentences.json and checks them. Use when the owner asks to build, rebuild or update the sentences or cards.
---

# Build sentences

Make simple Dutch flashcard sentences that use **only** the words in `words.csv`.

## 1. Make the allowed-word set

1. Read `words.csv` with a real CSV parser (values can contain quotes and commas).
   - There is no header row. Column 1 is **Dutch**. Column 2 is **English**.
   - The words come from more than one source, so the same word can appear more than once. Two rows are the same word when their Dutch values match after decoding HTML entities, lowercasing and trimming. Keep one.
   - Count the words left. This is `wordCount`.
2. For each Dutch value:
   1. Decode HTML entities (`&amp;` → `&`). Lowercase it.
   2. Split it into tokens on spaces, commas and `&`.
   3. Remove all characters that are not letters from each token. Keep `é`, `ë`, `ï` and other accented letters.
   4. Add each token that is not empty to the allowed set.
3. Keep the full entries (`dank je wel`, `tot ziens`) for the summary.

Known special cases:

- `a.u.b.` becomes the token `aub`.
- `frietje met` gives `frietje` and `met`. So `met` is allowed.
- `"de, het snoep"` gives `de`, `het`, `snoep`. `snoep` takes `de` or `het`.
- `ik ben` and `ik heet` give `ik`, `ben`, `heet`.
- `eten & drinken` gives `eten` and `drinken`. These are also verb forms.
- Some words have two rows (`ze` = she / they, `zij` = she / they, `morgen` = tomorrow / morning). Both meanings are allowed.

## 2. Find the verb forms

Find all verb forms in the allowed set. Use each form only with the subjects that are correct in Dutch.

## 3. Write the cards

Write 150–200 cards. Rules:

1. Very simple. Short. Present tense. One sentence per card.
2. Use **only** tokens from the allowed set. An inflected form is a new word, unless that exact form is in the set.
3. Use a new word only when there is no other way. Put it in `newWords`. Aim for zero new words in the pool.
4. No duplicate sentences. Vary subjects, nouns, adjectives, question words and patterns.
5. Correct Dutch: verb-second word order, `de`/`het`, verb forms, `niet` position.
6. `en` is natural English with the exact meaning of `nl`. Use "you (all)" for `jullie`. Use "they" or "she" for `ze`/`zij` to match the verb.
7. `nl` starts with a capital letter and ends with `.`, `?` or `!`.
8. `tip` is one short grammar note in plain English, or `""`. Give a tip on about one card in three. Good topics:
   - Verb second: `Morgen zijn wij daar.`
   - Yes/no questions start with the verb: `Zijn jullie blij?`
   - `niet` after the verb: `Wij roken niet.`
   - `wel` to confirm: `Wij zijn wel blij.`
   - `het` nouns: `het huis`, `het meisje`.
   - `jullie` (you all) and `je` (you).
9. Useful patterns:
   - `Ik ben <adjective>.` / `Ik ben de <noun>.` / `Ik ben hier.`
   - `Wij zijn <place word / adjective>.`
   - `De <noun> en de <noun> zijn <adjective / place>.`
   - `<Question word> zijn jullie?`
   - `Zijn zij <adjective>?` / `Ja, zij zijn <adjective>.` / `Nee, wij zijn niet <adjective>.`
   - `Misschien zijn ze daar.` / `Dan zijn wij blij.`
   - `Wij zijn blij, maar zij zijn niet blij.` / `... omdat ...` (verb at the end).
   - `Ben jij de leraar?` / `Hoe oud ben je?` / `Hoe heet de vrouw?`
   - `Wij eten brood met kaas.` / `Hoeveel koffie drinken jullie?` / `Eten jullie vlees of kip?`

Good:

```json
{ "id": "c014", "nl": "Morgen zijn wij daar.", "en": "Tomorrow we are there.", "tip": "Verb second: after 'morgen' the verb comes before the subject.", "newWords": [] }
```

Bad:

- `De man is oud.` — `is` is not in the list.
- `Wij zijn oude.` — `oude` is not in the list.

## 4. Write the file

Write `public/sentences.json`:

```json
{
  "generatedAt": "<ISO 8601 UTC time now, e.g. 2026-10-20T21:30:00Z>",
  "wordCount": 185,
  "cards": [
    { "id": "c001", "nl": "Wij zijn hier.", "en": "We are here.", "tip": "wij zijn = we are.", "newWords": [] }
  ]
}
```

- `id`: `c001`, `c002`, … in order.
- `newWords`: lowercase tokens, in sentence order, no duplicates.

## 5. Check the cards

Check each card. Fix or replace the cards that fail. Check again. Stop after 5 rounds.

1. Tokenize `nl` with the same rules as step 1: lowercase, split on spaces, remove characters that are not letters.
2. Each token that is not in the allowed set must be in `newWords`. Each word in `newWords` must be a token that is not in the set.
3. `nl` is unique in the pool (compare lowercase, without punctuation).
4. `id` is unique.
5. The pool has 150–200 cards.
6. `wordCount` is the same as the number of unique words in `words.csv` (step 1).
7. All fields are present and have the correct type.

You can write a short script to do this check. Put it in the scratchpad, not in the repository.

## 6. Limits

- Change only `public/sentences.json`.
- Do not change `words.csv`, `index.html`, `src/` or any other file.
- Do not build or deploy. The owner does this.

## 7. Summary

Print:

- Number of cards.
- Number of cards with new words.
- The new words.
- The verb forms found in step 2.
