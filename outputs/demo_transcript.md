Study Flashcard Generation Service - Demo
==============================================
Rule-based generation, grounding checks, page references and teacher review.

1. Generate a deck
----------------------------------------------
Lesson: Photosynthesis (Science), 3 pages
Candidates: 9; accepted: 9; rejected: 0; duplicates: 0
Quality: pass
  FC-001 p.1 Q: What is photosynthesis? | A: the process by which green plants make food using sunlight
  FC-002 p.1 Q: What is chlorophyll? | A: the green pigment that absorbs light energy
  FC-003 p.1 Q: What does photosynthesis require? | A: sunlight, water and carbon dioxide
  FC-004 p.1 Q: What is the function of chlorophyll? | A: to absorb light
  FC-005 p.2 Q: What are chloroplasts? | A: organelles found in plant cells

2. Teacher review, edit and override
----------------------------------------------
Unsupported edit rejected:
  - Answer is not grounded in the supplied lesson.
  - Answer does not appear on the cited page.
  - Answer does not appear in the source excerpt.
Review state: pending=4; approved=4; rejected=1; overrides=1
Quality after override: needs_attention

3. Export approved cards
----------------------------------------------
Default approved export: 3 grounded cards (overrides excluded).
CSV content:
  card_id,question,answer,page,source_excerpt,status,override
  FC-001,What is photosynthesis?,the process by which green plants make food using sunlight,1,Photosynthesis is the process by which green plants make food using sunlight.,approved,False
  FC-002,What is chlorophyll?,the green pigment that absorbs light energy,1,Chlorophyll is the green pigment that absorbs light energy.,approved,False
  FC-003,What does photosynthesis require?,"sunlight, water and carbon dioxide",1,"Photosynthesis requires sunlight, water and carbon dioxide.",approved,False

Explicit override export: 4 cards; flagged override card(s): FC-005

4. Rejection filter and duplicate checker
----------------------------------------------
Grounding edge cases: accepted 3; rejected 1
  Rejected CAND-002 p.1: Question refers to a pronoun rather than a lesson term.
Repeated practice: accepted 4; duplicates 2
  CAND-003 duplicates FC-001 (similarity 1.00)
  CAND-004 duplicates FC-002 (similarity 1.00)

5. Historical lesson with date cards
----------------------------------------------
  FC-004 p.2 When did the Battle of the Nile take place? -> 1798
  FC-007 p.2 When was the Great Pyramid of Giza built? -> 2560 BCE

6. Failure log (lesson text is not logged)
----------------------------------------------
Records: 5
  unsupported_edit card=FC-005 overridden=False - Answer is not grounded in the supplied lesson.; Answer does not appear on the cited page.; Answer does not appear in the source excerpt.
  unsupported_edit card=FC-005 overridden=True - Answer is not grounded in the supplied lesson.; Answer does not appear on the cited page.; Answer does not appear in the source excerpt.
  generation_rejected candidate=CAND-002 - Question refers to a pronoun rather than a lesson term.
  duplicate candidate=CAND-003
  duplicate candidate=CAND-004

Demo complete.
The default export contains only approved, grounded, non-override cards. Unsupported teacher overrides are visible but excluded unless explicitly requested.
