# Introductory Course 4th year — review queue

Generated from the converted files. Search a question by its **id** in Admin Console → Question Bank. Everything below is `Draft`; nothing is published.

| Flag | Questions | Blocking? |
|---|---|---|
| No correct answer | 7 | yes — cannot be answered |
| Figure already broken | 27 | yes — renders as a dead image |
| Figure hotlinked, still live | 56 | no — will rot, rehost |

## A. No correct answer (7)

The capture carried no `options[].is_correct`, and the explanation either names nothing or names something that cannot be trusted. The answer has to be supplied by hand.

| id | topic | explanation says | why it was not accepted | stem |
|---|---|---|---|---|
| `mcq-21357` | general-history-and-examination | (explanation names no answer) | only one option, the placeholder "Choose it" — broken at source | Give 2 rules to insure proper blood pressure measurement. |
| `mcq-21056` | gynecology | A) Amenorrhea. | says A, but option A is Oligomenorrhea; the wording names B | When a 46-year-old woman presents complaining of the absent menstrual  |
| `mcq-21591` | gynecology | E) Narrow pelvis | says E, but the question has only A–D; the wording names D | All the following conditions can cause fundal height to be less than d |
| `mcq-20992` | pediatrics | (explanation names no answer) | explanation names no answer at all | Which of the following is NOT a symptom of respiratory distress syndro |
| `mcq-21531` | pediatrics | A) Mongolian spot | options are bare image labels, so the letter cannot be corroborated | One of the following is a normally seen rash in children: |
| `mcq-21905` | pediatrics | D) Abnormal | says D, but the question has only A–B; the wording names B | A spleen palpable 4 cm under the ribs on the left side of the body is  |
| `mcq-21841` | surgery | C) Deep vein thrombosis (they said that the answer is confirmed by the doctor) | answer text trails into commentary, below the 0.3 match threshold | The feature shown in the image is suggestive for: |

## B. Figure already broken (27 questions)

These point at a third-party host that no longer serves the image. A question reading "the image shown" with a dead figure must not be published.

| id | topic | stem | dead figure | why |
|---|---|---|---|---|
| `mcq-20964` | neurology | Which of the following nerves is responsible for the pto | upload.wikimedia.org | DEAD HTTP 429 |
| `mcq-21019` | surgery | A 54-year-old male presents with difficulty urinating an | luna.gale.com | DEAD HTTP 404 |
| `mcq-21027` | others | Direct Coombs test is used for detection of: | upload.wikimedia.org | DEAD HTTP 400 |
| `mcq-21038` | neurology | Which of the following is part of the facial nerve exami | researchgate.net | DEAD HTTP 403 |
| `mcq-21041` | surgery | Pain in the left shoulder that is felt due to a splenic  | upload.wikimedia.org | DEAD HTTP 429 |
| `mcq-21068` | surgery | Which of the following hormones or neurotransmitters inc | images-provider.frontiersin.org | DEAD URLError |
| `mcq-21076` | surgery | All of the following are predisposing factors for kidney | researchgate.net | DEAD HTTP 403 |
| `mcq-21089` | surgery | Which of the following is not a voiding symptom: | researchgate.net | DEAD HTTP 403 |
| `mcq-21093` | pediatrics | All of the following can cause umbilical discharge excep | researchgate.net | DEAD HTTP 403 |
| `mcq-21105` | pediatrics | Which of the following skin lesions indicates a serious  | scontent.famm10-1.fna.fbcdn.net | DEAD HTTP 403 |
| `mcq-21126` | neurology | If the tongue deviates to the right, which nerve would b | upload.wikimedia.org | DEAD HTTP 429 |
| `mcq-21127` | neurology | In a patient with left sixth nerve (abducens) palsy, you | upload.wikimedia.org | DEAD HTTP 429 |
| `mcq-21134` | neurology | Abducens nerve (cranial nerve VI) damage leads to: | upload.wikimedia.org | DEAD HTTP 429 |
| `mcq-21152` | internal-medicine | What is being assessed? | upload.wikimedia.org | DEAD HTTP 429 |
| `mcq-21154` | surgery | What lymph node is showing inflammation in the image? | meded.ucsd.edu | NOT-IMAGE 200 text/html; charset=UTF-8 |
| `mcq-21156` | neurology | What is being tested? | nursingcenter.com | DEAD HTTP 403 |
| `mcq-21208` | internal-medicine | See this technique being performed on the patient’s ches | upload.wikimedia.org | DEAD HTTP 429 |
| `mcq-21215` | neurology | Look at the image, what neurological sign is being exami | nursingcenter.com | DEAD HTTP 403 |
| `mcq-21229` | general-history-and-examination | What structure is being examined in this image? | meded.ucsd.edu | NOT-IMAGE 200 text/html; charset=UTF-8 |
| `mcq-21239` | neurology | A defect in which cranial nerve causes this defect shown | upload.wikimedia.org | DEAD HTTP 429 |
| `mcq-21251` | neurology | What sign is being elicited in this patient? | nursingcenter.com | DEAD HTTP 403 |
| `mcq-21253` | neurology | See this finding in the patient’s eye movement, which cr | upload.wikimedia.org | DEAD HTTP 429 |
| `mcq-21256` | internal-medicine | See this auscultation being performed at position 4 on t | upload.wikimedia.org | DEAD HTTP 429 |
| `mcq-21354` | surgery | What do you see in this image? | meded.ucsd.edu | NOT-IMAGE 200 text/html; charset=UTF-8 |
| `mcq-21355` | surgery | This sign is seen in which condition? | nursingcenter.com | DEAD HTTP 403 |
| `mcq-21355` | surgery | This sign is seen in which condition? | upload.wikimedia.org | DEAD HTTP 400 |
| `mcq-21469` | pediatrics | The dysmorphic feature in the following picture is: | ssl.adam.com | DEAD URLError |
| `mcq-21510` | pediatrics | The prominent dysmorphic feature in the following pictur | researchgate.net | DEAD HTTP 403 |

## C. Figure hotlinked but still live (56 questions)

These render today, but they are served by someone else and will eventually break. `python data\imports\upload_images.py` re-hosts every reachable one into the `question-images` bucket.

| id | topic | figures | hosts |
|---|---|---|---|
| `mcq-21092` | pediatrics | 1 | img.lb.wbmdstatic.com |
| `mcq-21139` | internal-medicine | 2 | simpleosce.com |
| `mcq-21149` | internal-medicine | 1 | upload.wikimedia.org |
| `mcq-21151` | internal-medicine | 1 | upload.wikimedia.org |
| `mcq-21210` | internal-medicine | 2 | simpleosce.com |
| `mcq-21211` | internal-medicine | 2 | simpleosce.com |
| `mcq-21218` | surgery | 2 | simpleosce.com |
| `mcq-21244` | internal-medicine | 2 | simpleosce.com |
| `mcq-21409` | pediatrics | 1 | sensorysid.com |
| `mcq-21443` | pediatrics | 1 | sensorysid.com |
| `mcq-21456` | pediatrics | 1 | apps.uworld.com |
| `mcq-21467` | pediatrics | 2 | apps.uworld.com |
| `mcq-21470` | pediatrics | 1 | sensorysid.com |
| `mcq-21479` | pediatrics | 1 | sensorysid.com |
| `mcq-21483` | pediatrics | 1 | sensorysid.com |
| `mcq-21484` | pediatrics | 3 | apps.uworld.com |
| `mcq-21493` | pediatrics | 1 | sensorysid.com |
| `mcq-21494` | pediatrics | 1 | sensorysid.com |
| `mcq-21500` | pediatrics | 1 | craniofacialteamtexas.com |
| `mcq-21508` | pediatrics | 1 | sensorysid.com |
| `mcq-21509` | pediatrics | 1 | sensorysid.com |
| `mcq-21521` | pediatrics | 1 | sensorysid.com |
| `mcq-21523` | pediatrics | 1 | apps.uworld.com |
| `mcq-21530` | pediatrics | 3 | apps.uworld.com |
| `mcq-21536` | pediatrics | 1 | sensorysid.com |
| `mcq-21538` | pediatrics | 1 | encrypted-tbn0.gstatic.com |
| `mcq-21553` | gynecology | 1 | media-us.amboss.com |
| `mcq-21596` | gynecology | 1 | apps.uworld.com |
| `mcq-21620` | gynecology | 1 | media-us.amboss.com |
| `mcq-21630` | neurology | 1 | media-us.amboss.com |
| `mcq-21632` | surgery | 3 | apps.uworld.com |
| `mcq-21634` | internal-medicine | 1 | cdn.lecturio.com |
| `mcq-21666` | surgery | 1 | apps.uworld.com |
| `mcq-21670` | neurology | 1 | encrypted-tbn0.gstatic.com |
| `mcq-21684` | orthopedics | 1 | apps.uworld.com |
| `mcq-21699` | neurology | 1 | apps.uworld.com |
| `mcq-21702` | others | 1 | upload.wikimedia.org |
| `mcq-21748` | pediatrics | 2 | apps.uworld.com |
| `mcq-21793` | gynecology | 1 | apps.uworld.com |
| `mcq-21821` | general-history-and-examination | 1 | apps.uworld.com |
| `mcq-21841` | surgery | 2 | apps.uworld.com |
| `mcq-21844` | surgery | 1 | apps.uworld.com |
| `mcq-21849` | internal-medicine | 1 | apps.uworld.com |
| `mcq-21856` | surgery | 1 | media-us.amboss.com |
| `mcq-21866` | general-history-and-examination | 1 | apps.uworld.com |
| `mcq-21870` | surgery | 1 | apps.uworld.com |
| `mcq-21874` | surgery | 1 | media-us.mbscf.com |
| `mcq-21876` | internal-medicine | 1 | apps.uworld.com |
| `mcq-21877` | surgery | 4 | apps.uworld.com |
| `mcq-21883` | surgery | 1 | media-us.mbscf.com |
| `mcq-21887` | pediatrics | 1 | sensorysid.com |
| `mcq-21888` | pediatrics | 1 | encrypted-tbn0.gstatic.com |
| `mcq-21906` | pediatrics | 1 | apps.uworld.com |
| `mcq-21907` | general-history-and-examination | 1 | apps.uworld.com |
| `mcq-21921` | pediatrics | 2 | apps.uworld.com |
| `mcq-21928` | pediatrics | 2 | apps.uworld.com |

