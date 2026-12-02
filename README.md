# grounded-or-not

A small checker for support-bot answers. Give it the policy document the bot was supposed to answer from, plus the bot's answer, and it goes through the answer claim by claim: supported, partly supported, contradicted, or not in the policy at all.

Plain Python 3.9+, no dependencies, no API calls. Every result is deterministic.

Live demo: https://siddhu-6.github.io/grounded-or-not/demo/ (the same Python code, run in the browser with Pyodide)

## Run it

```
python3 -m grounded --examples     # runs the 6 example cases and checks them against my labels
python3 -m unittest -v             # tests
```

On your own text:

```
python3 -m grounded examples/policy.md "Refunds go to the original payment method within 3 business days."
python3 -m grounded examples/policy.md -f answer.txt --require "5-10 business days" --json
```

The CLI exits with 1 if anything in the answer isn't fully supported or a required fact is missing, so you can use it in a script.

As a function:

```python
from grounded import check

report = check(reference_text, answer_text, required=["5-10 business days"])
print(report.overall)
for claim in report.claims:
    print(claim.verdict, claim.text, claim.evidence)
```

## Example output

```
Customer: My order arrived damaged. What should I do?

Overall: partly grounded  (3 supported, 1 partial, 1 unsupported)

  SUPPORTED     Contact us within 7 days of delivery
                ref: If your order arrived damaged, contact us within 7 days of delivery.
  SUPPORTED     we'll send a replacement or a full refund.
                ref: We will send a replacement or a full refund
  SUPPORTED     You don't need to send the item back.
                ref: you do not need to send the item back.
  PARTIAL       Refunds go to your original payment method or to store credit, whichever you prefer.
                ref: Refunds go to the original payment method.
                not in ref: store, credit, prefer
  UNSUPPORTED   We'll also add a $20 credit to your account for the trouble.
                nothing in the reference backs this

  Skipped as filler: Sorry about that!
```

## How it decides

1. **Split the answer into claims.** Sentences first, then clauses joined by `;`, `, but`, or `and` followed by a new subject ("...and we'll send a replacement"). A list like "unused, clean, and boxed" stays one claim. Sentences with no content words ("Yes.", "Sorry about that!") are skipped as filler.
2. **Split the reference the same way.** Each reference line also picks up the words of the markdown heading above it, so a line under `## Refunds` counts as being about refunds even if it never says the word.
3. **Reduce to content words and numbers.** Lowercase, drop stopwords, crude suffix stemming (returned/returns/return all match), a short synonym list (bought/purchased). Numbers keep their unit: `$6.95`, `10%`, `5-10 business days` becomes 5 days and 10 days, and `two weeks` becomes 14 days.
4. **Find evidence.** For each claim, pick the reference line containing the largest share of the claim's content words. If that line covers less than 80% but a second line covers at least 30% by itself, use both, since one answer sentence often merges two policy lines.
5. **Give a verdict.**
   - *unsupported*: under 50% of the claim's words are in the evidence. The policy isn't talking about this.
   - *contradicted*: on topic, but a number differs from the policy's number in the same unit (3 business days vs 5-10), or one side has a negation the other doesn't ("can be refunded" vs "are not refundable").
   - *supported*: at least 80% of the words are covered and every number matches.
   - *partial*: anything in between. The output lists the words and numbers it couldn't find.
6. **Label the whole answer**: grounded, partly grounded, not grounded, contradicts reference, or off topic (nothing supported, and under 25% of the answer's words appear anywhere in the policy).
7. **Required facts** (the optional stretch): short phrases a correct answer must contain, like `"5-10 business days"`. A fact counts as present if 80% of its words and all of its numbers show up somewhere in the answer.

The thresholds sit at the top of `grounded/checker.py`. I picked them by hand from these examples, not from any bigger dataset, so they're a starting point.

## Example cases

All in `examples/cases.json`, checked against one made-up returns policy (`examples/policy.md`). Each case has the customer's question (for context only, the checker doesn't use it), the bot's answer, the facts a correct answer needs, and the labels I'd give by hand. I wrote the labels before running the checker on each case. `tests/test_examples.py` fails if the checker disagrees with them.

| case | what's in the answer | result |
|---|---|---|
| supported | every sentence restates the policy | grounded |
| not supported | a free courier pickup and a 10% store-credit bonus, neither of which exists | not grounded, 2 required facts missing |
| in between | right about the 7-day window, half right about refunds (adds store credit), invents a $20 credit | partly grounded |
| contradicts | says Final Sale items can be returned and refunds take 3 business days | contradicts reference |
| off topic | asked about returns, talks about rug materials | off topic |
| incomplete | everything it says is true, but it never says how long the refund takes | grounded, missing "5-10 business days" |

The last one is why required facts are useful: a checker that only asks "is this backed by the policy?" passes an answer that dodges the question.

## Where it gets it wrong

It's word overlap with a couple of rules on top, so it fails in predictable ways. The first four are in `tests/test_known_gaps.py` as expected failures. They assert what a person would say, so if a change ever fixes one, unittest reports an unexpected success.

- **Paraphrase.** "You'll get your money back on the card you paid with" means the same as "Refunds go to the original payment method", but shares almost no words, so it comes out unsupported.
- **One wrong word in a short claim.** "You can *cancel* a return from the Orders page" matches 4 of 5 words of "*Start* a return from the Orders page" and passes as supported. In a short claim, one word can carry the whole meaning but it's only 20% of the score.
- **Quantifiers.** "All items can be returned within 30 days" passes because "all" and "most" are both stopwords. The policy says most, and Final Sale items can't be returned at all.
- **Negation is just "is there a not/no/never/n't".** "Return it no later than 30 days after delivery" gets flagged as contradicting "within 30 days".
- **Ranges are compared number by number.** "7 business days" counts as contradicting "5-10 business days". For a promise to a customer that's arguably right, but it's luck, not logic.
- **No context.** It never sees the question, so a word the customer used ("lamp") counts against the answer. And a short claim with a pronoun like "It's free." gets matched to whichever policy line has "free" in it.
- **Thresholds are tuned on six cases.** The line between "not grounded" and "off topic" especially is fuzzy. Both mean nothing in the answer is supported.

## One thing I'd change

I'd replace the word-overlap score with a small entailment (NLI) model run locally, and use it for the supported / partial / unsupported decision. The number and negation checks would stay as hard rules on top. NLI handles paraphrase and the "one wrong word" case far better than counting words, but small NLI models are unreliable with exact numbers, and in a refund policy the numbers (days, fees, amounts) are what customers act on. That way the parts that matter most stay deterministic.

Second on the list: pass the customer's question in, so words the customer used don't count against the answer, and so required facts could be suggested from the question instead of written by hand.

## Layout

```
grounded/checker.py    evidence matching, verdicts, required facts (the main logic)
grounded/text.py       claim splitting, stemming, numbers and units
grounded/cases.py      loads examples/cases.json and diffs against the labels
grounded/__main__.py   CLI
demo/index.html        browser demo for GitHub Pages, loads the Python files above with Pyodide
examples/policy.md     the reference document
examples/cases.json    the six cases with hand labels
tests/                 example cases, unit tests for each rule, known gaps
```
