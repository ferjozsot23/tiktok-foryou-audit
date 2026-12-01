# Ethics and terms of service

## Design

* **No human participants.** The accounts were created for the audit. The study observes only the public content that TikTok recommended to them.
* The accounts were registered as adults (birth years 2002-2007, aged 18-24 during the sessions). The results **do not extend to minors**.
* The study measures **exposure, not effect**: a score describes potential risk of a video for an unspecified viewer; it says nothing about what any person felt or did.

## Terms of service

Automated collection may breach TikTok's terms of service. The study kept it small: 12 accounts and 36 sessions, one browser, a fixed viewing rule, no likes, follows,
comments or searches during capture. The repository contains **no** code to create accounts, to train accounts, or to run collection at scale. If you run the collection code,
you are responsible for complying with the platform's terms and with the law that applies to you; use it on accounts you own and at small scale.

## Creators and personal data

* Creator usernames are recorded during capture but are **pseudonymized** in the released data; profile URLs are removed; `@mentions` in texts are pseudonymized (details in [`DATA.md`](DATA.md)).
* Descriptions, hashtags and transcripts are public content written or spoken by third parties. They remain under their authors' rights and are shared for verification only (see `data/LICENSE.md`).
  The pseudonymization is not a guarantee of anonymity: a person's words or name can still appear in a text.
* **Do not use the scores to judge, rank or publicly label individual creators.** They are the output of a text-only classifier validated on 49 videos (kappa = 0.671 inside the calibration sample;
  the two human annotators agreed at kappa = 0.334), and the classifier saw no image or audio features.
* Takedown: if you are a creator and want a post removed from the data, open an issue with its `video_id`.

## Annotators

Two psychologists labelled 51 videos independently from the description, hashtags and audio. Only their labels are published, not their free-text reasons.

## Responsible use

The code and data are released for research on recommender systems and digital well-being. They should not be used to profile or target individuals, nor to produce or amplify harmful content.
The risk categories are the study's operational definitions (Table II of the paper), not clinical measures.
