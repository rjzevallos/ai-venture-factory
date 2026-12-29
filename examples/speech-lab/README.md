# Word recognition for low-resource languages

> Quiero desarrollar una plataforma de reconocimiento de voz para lenguas de bajos recursos.
>
> *(I want to develop a speech recognition platform for low-resource languages.)*

![The page recognises an invented word made with a synthetic voice, and shows its waveform](pictures/recognised.png)

**What the company decided.** A community with few recordings cannot train a large model, so the sample recognises separate words of a small
vocabulary, with three recordings of each. A specialist in speech recognition and one in language documentation joined five employees. A recogniser
that runs in the browser won over a pretrained model, which is the way for the real product but could not be run or measured here.

**What it made**

- `recognizer.mjs` and its 25 unit tests: speech features, comparison with templates, and refusal of what it does not know.
- `voice_service.py` and `voz.html`: a service for languages, words and consent, and its page. Only features are stored; the sound stays in the browser.
- `guia-comunidad.md` and `siguiente-etapa.md`: a guide to record with consent, and the rules to decide on the next stage with real voices.

![A word outside the vocabulary is refused](pictures/refused.png)

**How it was judged.** The first build was rejected with function 2: the server returned less than the page expected, and three steps of the page
failed. Those three were a mistake of our own visitor, which clicked while the page was still scrolling, and we fixed it. The server and the guide were
corrected; the correction of the page was refused because it was too long. After that all 21 steps passed, with 3 of 5 in the three scores.
[All the records](evaluation.md)

A second version was made later from nothing, with a plan for real data and with word and letter error rates. It was **not** accepted: its page never asked its service, so nothing
was kept. [What happened](../../docs/results.md#criteria-that-are-still-not-met-as-written)

**What is missing.** **There is no accuracy figure, because no real voice was used**: every test uses a synthetic voice, and no microphone was tried. It does
not transcribe continuous speech. Consent and voice data need a legal review before anybody is recorded.

Try it on Linux with Bubblewrap, then press the yellow button:

```bash
cd product
node --test recognizer.test.mjs
python3 serve.py voice_service.py voz.html --demo
```
