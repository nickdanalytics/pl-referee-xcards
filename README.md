# Premier League Referee Discipline: xCards, Club Bias and VAR

Players and teams are analysed in great detail, but referees receive far less attention. With each place in the table worth around £3.8 million in 2025/26, their decisions can have a direct impact on a club's finances. This project uses twelve seasons of Premier League data to look at how consistent referees are, whether clubs are treated differently, and how VAR and recent rule changes have affected the game.

[![The dashboard home page: a tactics board showing how the project was built, step by step](https://nickdanalytics.github.io/pl-referee-xcards/readme-hero.png)](https://nickdanalytics.github.io/pl-referee-xcards/)

**[Explore the interactive dashboard](https://nickdanalytics.github.io/pl-referee-xcards/)** (referees, a pick-your-club page ranking current referees against your club, a referee map, VAR and stoppage time, and a page of improbable Premier League stats).

## Key findings

- **Away teams' higher card count disappeared during Covid.** Away teams are normally shown more cards than home teams, even when the sides are evenly matched. When matches were played behind closed doors, the difference all but vanished.
- **Referees don't seem to single out clubs, even if it feels that way.** I compared how 32 referees have carded the clubs they've regularly taken charge of. A few looked harsh on one club, but no more than you'd get by chance.
- **Matches are longer, but VAR isn't the main reason.** A VAR review adds about half a minute. The bigger change came in 2023/24, when referees started adding on the time actually lost, and second-half stoppage time went up by about two minutes.
- **More matches are being decided after the 90th minute.** Before 2023/24, a stoppage-time goal changed who got the points in about 23 matches a season. Now it's around 43. However, longer added time doesn't tell the whole story.

**Tools:** Alteryx Designer and KNIME (ETL) · Python (pandas, statsmodels, scikit-learn, SHAP, SciPy, pytest) · Tableau Public · Observable Framework and Plot (GitHub Pages, GitHub Actions) · GitHub Codespaces

**How I used AI:** I used Claude throughout this project. It wrote the Python and dashboard code and suggested statistical methods. I decided what to investigate, built the Alteryx, KNIME and Tableau work with its guidance, questioned the results and made the final calls on what to include.

## More detail

- [Project details](docs/project_details.md): all the key findings, data sources, method, build order, what I expected before the results, my perspective as a fan, and how to run the code
- Write-ups for each stage: [referee bias](docs/bias_findings.md) · [VAR](docs/var_findings.md) · [machine learning](docs/rf_findings.md) · [oddities](docs/oddities_findings.md) · [extensions](docs/stage4_findings.md)
- [Decision log](docs/decisions.md): every method choice, with its date
- [Tableau dashboard](https://public.tableau.com/app/profile/nicholas.dartford/viz/PremierLeagueRefereeBias/RefereeBiasDashboard) (Stage 1)

## Licensing and credits

- **Code and documentation:** MIT licence (see [`LICENSE`](LICENSE)).
- **Data:** belongs to its original sources and is not redistributed here. Match data from [Football-Data.co.uk](https://www.football-data.co.uk/); goal, penalty, card and final-whistle events from [ESPN](https://www.espn.co.uk/football/); ball-in-play figures from Opta via [The Analyst](https://theanalyst.com/); Key Match Incidents verdicts as reported by [ESPN](https://www.espn.co.uk/football/) and [GiveMeSport](https://www.givemesport.com/).
