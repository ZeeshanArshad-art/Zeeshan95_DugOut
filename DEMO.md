# Two-minute demo

1. Open /docs. Execute GET /health and show 142 players. Explain that the roster is keyed by player ID.
2. Execute POST /teams with the Zeus example. Point out the returned ID. Set both leaders to P029 and retry to show a 400. The rejected request creates no team.
3. Enter the successful ID in GET /teams/{team_id}/points. Show 12 matches and 1,988 points. Match eight contributed 444. Shadab earns twice his base score and Sikandar earns one and a half times his base score.
4. Explain why the historical report differs. Two innings of 25 earn no milestone bonus. Scoring their sum as 50 would incorrectly add 16. This is why the program groups by match before adding season totals.
5. Run GET /teams/{team_id}/suggest with the saved ID. The optimiser finds 3,032 points within 100 credits. The gap of 1,044 measures past results. No team is saved until you register one.
6. Show test_twist_endpoint. The test registers the proposed XI and checks its actual score against 3,032.

## Two lines for the class group

I built Auto-pick to find the highest scoring legal XI across our 12 matches.  
I checked the result by registering the suggestion and scoring it again through the API.
