// Club badges: each club's main kit colour and a three-letter code, drawn as a simple
// round badge. Official crests are trademarks, so the dashboard does not use them.
export const CLUBS = {
  "Arsenal": {code: "ARS", bg: "#EF0107", fg: "#FFFFFF"},
  "Aston Villa": {code: "AVL", bg: "#670E36", fg: "#95BFE5"},
  "Bournemouth": {code: "BOU", bg: "#DA291C", fg: "#000000"},
  "Brentford": {code: "BRE", bg: "#E30613", fg: "#FFFFFF"},
  "Brighton": {code: "BHA", bg: "#0057B8", fg: "#FFFFFF"},
  "Burnley": {code: "BUR", bg: "#6C1D45", fg: "#99D6EA"},
  "Chelsea": {code: "CHE", bg: "#034694", fg: "#FFFFFF"},
  "Crystal Palace": {code: "CRY", bg: "#1B458F", fg: "#C4122E"},
  "Everton": {code: "EVE", bg: "#003399", fg: "#FFFFFF"},
  "Fulham": {code: "FUL", bg: "#FFFFFF", fg: "#000000"},
  "Huddersfield": {code: "HUD", bg: "#0E63AD", fg: "#FFFFFF"},
  "Leeds": {code: "LEE", bg: "#FFFFFF", fg: "#1D428A"},
  "Leicester": {code: "LEI", bg: "#003090", fg: "#FDBE11"},
  "Liverpool": {code: "LIV", bg: "#C8102E", fg: "#FFFFFF"},
  "Man City": {code: "MCI", bg: "#6CABDD", fg: "#1C2C5B"},
  "Man United": {code: "MUN", bg: "#DA291C", fg: "#FBE122"},
  "Newcastle": {code: "NEW", bg: "#241F20", fg: "#FFFFFF"},
  "Norwich": {code: "NOR", bg: "#FFF200", fg: "#00A650"},
  "Nott'm Forest": {code: "NFO", bg: "#DD0000", fg: "#FFFFFF"},
  "Sheffield United": {code: "SHU", bg: "#EE2737", fg: "#FFFFFF"},
  "Southampton": {code: "SOU", bg: "#D71920", fg: "#FFFFFF"},
  "Stoke": {code: "STK", bg: "#E03A3E", fg: "#FFFFFF"},
  "Sunderland": {code: "SUN", bg: "#EB172B", fg: "#FFFFFF"},
  "Swansea": {code: "SWA", bg: "#FFFFFF", fg: "#121212"},
  "Tottenham": {code: "TOT", bg: "#132257", fg: "#FFFFFF"},
  "Cardiff": {code: "CAR", bg: "#0070B5", fg: "#FFFFFF"},
  "Hull": {code: "HUL", bg: "#F5A12D", fg: "#000000"},
  "Ipswich": {code: "IPS", bg: "#3A64A3", fg: "#FFFFFF"},
  "Luton": {code: "LUT", bg: "#F78F1E", fg: "#002D62"},
  "Middlesbrough": {code: "MID", bg: "#E11B22", fg: "#FFFFFF"},
  "QPR": {code: "QPR", bg: "#1D5BA4", fg: "#FFFFFF"},
  "Watford": {code: "WAT", bg: "#FBEE23", fg: "#ED2127"},
  "West Brom": {code: "WBA", bg: "#122F67", fg: "#FFFFFF"},
  "West Ham": {code: "WHU", bg: "#7A263A", fg: "#1BB1E7"},
  "Wolves": {code: "WOL", bg: "#FDB913", fg: "#231F20"}
};

// Football-Data short names -> how fans write them
export const CLUB_NAMES = {"Man City": "Manchester City", "Man United": "Manchester United", "Nott'm Forest": "Nottingham Forest",
  "Tottenham": "Tottenham Hotspur", "Wolves": "Wolverhampton Wanderers", "Newcastle": "Newcastle United", "West Ham": "West Ham United",
  "Brighton": "Brighton & Hove Albion", "Leeds": "Leeds United", "Leicester": "Leicester City", "Norwich": "Norwich City",
  "Stoke": "Stoke City", "Swansea": "Swansea City", "West Brom": "West Bromwich Albion", "Huddersfield": "Huddersfield Town",
  "Bournemouth": "AFC Bournemouth", "Cardiff": "Cardiff City", "Hull": "Hull City", "Ipswich": "Ipswich Town", "Luton": "Luton Town", "QPR": "Queens Park Rangers"};
export const fullName = (t) => CLUB_NAMES[t] ?? t;

// Referee names as fans know them (Football-Data uses initials)
export const REF_NAMES = {
  "S Attwell": "Stuart Attwell", "J Brooks": "John Brooks", "D England": "Darren England", "P Bankes": "Peter Bankes",
  "C Pawson": "Craig Pawson", "T Bramall": "Tom Bramall", "M Salisbury": "Michael Salisbury", "A Taylor": "Anthony Taylor",
  "T Robinson": "Tim Robinson", "R Jones": "Rob Jones", "C Kavanagh": "Chris Kavanagh", "P Tierney": "Paul Tierney",
  "S Barrott": "Sam Barrott", "S Hooper": "Simon Hooper", "T Harrington": "Tony Harrington", "J Gillett": "Jarred Gillett",
  "M Oliver": "Michael Oliver", "A Madley": "Andy Madley", "M Dean": "Mike Dean", "G Scott": "Graham Scott",
  "L Probert": "Lee Probert", "D Coote": "David Coote", "M Atkinson": "Martin Atkinson", "J Moss": "Jon Moss", "K Friend": "Kevin Friend", "R Madley": "Bobby Madley",
  "R East": "Roger East", "M Jones": "Mike Jones", "N Swarbrick": "Neil Swarbrick", "M Clattenburg": "Mark Clattenburg",
  "L Mason": "Lee Mason", "A Marriner": "Andre Marriner"
};
export const refName = (r) => REF_NAMES[r] ?? r;

export function badge({code, bg, fg}, size = 64) {
  return `<svg width="${size}" height="${size}" viewBox="0 0 64 64" role="img" aria-label="${code}">
    <circle cx="32" cy="32" r="30" fill="${bg}" stroke="#1F2937" stroke-opacity="0.15" stroke-width="2"/>
    <text x="32" y="38" text-anchor="middle" font-family="Inter, system-ui, sans-serif" font-weight="800" font-size="17" fill="${fg}">${code}</text>
  </svg>`;
}
