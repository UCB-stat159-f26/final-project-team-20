# Lukas

## What I did

Lukas set up the project's folder structure so each team member could work independently in their own question folders. He audited the Calls for Service, Cases, and Collision datasets and chose the shared analysis window (January 2021 to June 2026). He completed Questions 7 and 8. Question 7 compares monthly call categories against monthly reported cases using Spearman correlations, with robustness checks and a multiple-comparison correction. Question 8 compares the busiest streets for police calls with the streets where collisions happen most often, using normalized street names. He wrote and tested the helper functions for both questions, produced the figures and tables, and wrote the narrative for each.

## Personal reflections

Testing my two questions taught me that data can confirm some of our intuitions and fail to support others. In Question 7, I expected that months with more reported crime would also have more calls in certain categories. The relationships were weak, and most did not hold up once I accounted for shared trends and tested many categories at once. That doesn't prove there is no relationship, but it does mean I found no strong evidence for one, and I think it was valuable to test the assumption instead of simply relying on intuition.

Question 8 went the other way. The top five streets were identical for calls and collisions, and the rank correlation across streets that appear in both datasets was about 0.86. This suggests that the same major streets dominate both datasets. I learned to be careful with this result, though, because I did not adjust for street length or traffic volume, so busy, long streets would rank high in almost any count.

The most frustrating and confusing part was cleaning the data. The calls had no coordinates, so I had to compare locations using street names, and small formatting differences created problems. For example, abbreviations could split street names incorrectly, and a truncated "MLK" key hid 60 collisions until I caught it. I also ran into a testing problem where every question folder had a test file with the same name.

If I did this again, I would check the location fields in each dataset before choosing a research question, so I could plan the spatial comparison earlier. I would also agree on shared choices (time window, what "crime" means, the data cleaning rules) with my teammates sooner, and I would adjust for street length or traffic volume in Question 8.

