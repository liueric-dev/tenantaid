// Fixed wording, from the copy glossary in docs/frontend/build-spec.md section 5. Change it there first.

export const DISCLAIMER = 'Information from NYC housing law, not legal advice.'
export const NEVER_CONTACTS = 'TenantAid never contacts your landlord or 311 for you.'
// On the notice card when /api/explain failed: fixed words, never the API's text.
export const QUOTE_UNCHECKED = "The quote from the law couldn't be checked right now."
// "Gas smell, sparks or a ceiling coming down? Call 911." The 911 is a link, so the line is split around it.
export const EMERGENCY_BEFORE = 'Gas smell, sparks or a ceiling coming down? Call '
export const EMERGENCY_AFTER = '.'
// The same numbers as pipeline.LEGAL_AID / REFERRAL in the API.
export const LEGAL_HELP =
  'A free tenant lawyer can look at your situation: Legal Aid Society 212-577-3300, or Legal Services NYC 917-661-4500, or call 311 and ask for the Tenant Helpline.'

// Legal Aid Society's number from LEGAL_HELP, for the call button.
export const LEGAL_AID_TEL = '2125773300'

export const CLASS_HEADER: Record<string, string> = {
  C: 'Most serious (class C)',
  B: 'Serious (class B)',
  A: 'Less serious (class A)',
}
export const CLASS_ON_NOTICE: Record<string, string> = {
  A: 'Non-hazardous',
  B: 'Hazardous',
  C: 'Immediately hazardous',
}

// The eight problems the app checks. The API's titles still say "Mould" until build step 9.
export const PROBLEM_TITLES: Record<string, string> = {
  'heat-hot-water': 'Heat and hot water',
  mold: 'Mold',
  leak: 'Leaks',
  'peeling-paint': 'Peeling paint and lead',
  'wall-ceiling-damage': 'Wall and ceiling damage',
  pests: 'Pests',
  'smoke-co-detector': 'Smoke and carbon monoxide detectors',
  window: 'Windows and window guards',
}

export const STARTERS = [
  "My hot water isn't hot",
  "There's mold in my bathroom",
  "My landlord won't fix a leak",
  'Can my landlord retaliate if I complain?',
]

export const FIRST_VISIT = {
  title: "What's wrong in your apartment?",
  lede: "Describe it or send a photo. I'll show you what NYC housing law says about it, what your landlord has to do, and the steps tenants can take.",
  placeholder: 'The ceiling in my bathroom is leaking',
  sampleTitle: 'Try a sample case, no sign-in',
  sampleLine: 'Hot water below 120°F · class C · quote checked',
}

// Your issues and the empty home (HomeCases.dc.html, EmptyHome.dc.html).
export const HOME = {
  title: 'Your issues',
  newLabel: 'Something new?',
  newPlaceholder: 'Describe it',
  // HomeCases says "or add it to one you have"; that waits for the chat's action (build step 7).
  newHelp: "I'll start a new issue for it.",
  open: 'Open',
  fixed: 'Fixed',
  // EmptyHome says "Nothing reported yet"; the glossary keeps "report" for 311.
  emptyTitle: 'No issues yet',
  emptyBody:
    "When something breaks, describe it or send a photo. I'll check it against NYC housing law and show you what the law requires of your landlord.",
  emptyLabel: 'Describe a problem',
  emptyPlaceholder: 'The kitchen sink is leaking',
  canCheck: 'What I can check',
  canCheckList: [
    'Leaks and water damage',
    'Mold',
    'Peeling paint',
    'Cracked walls, ceilings',
    'Roaches, mice, bedbugs',
    'Smoke and CO detectors',
    'Broken windows, guards',
    'Heat and hot water',
  ],
}

// How each question reads on the QuestionCard, worded as answers (build-spec component 6). A fact not listed here
// uses the API's own question, with Yes/No for a yes-or-no question.
type QuestionCopy = {
  label?: string
  // Worded by a fact the tenant's description already gave: "Is it the hot water?" when they wrote about the water.
  labelBy?: { fact: string; labels: Record<string, string> }
  help?: string
  choices?: { label: string; value: boolean | number | string | null }[]
}
export const QUESTION_COPY: Record<string, QuestionCopy> = {
  'confirm:heat-hot-water': {
    label: 'Is it about the heat or the hot water?',
    labelBy: { fact: 'hhw_problem', labels: { hot_water: 'Is it the hot water?', heat: 'Is it the heat?' } },
  },
  'confirm:window': {
    labelBy: {
      fact: 'window_problem',
      labels: {
        guard: 'Is a window guard missing or broken?',
        glass_or_lock: "Is the window's glass, frame or lock broken?",
        bars: 'Are there bars or a gate on the window?',
      },
    },
  },
  'confirm:mold': {
    label: 'Is it mold?',
    choices: [
      { label: 'Yes', value: true },
      { label: 'No, dirt or a shadow', value: false },
    ],
  },
  location: {
    label: 'Where is it?',
    choices: [
      { label: 'In my apartment', value: 'dwelling unit' },
      { label: 'A hallway or shared area', value: 'common area' },
    ],
  },
  mold_area_sqft: {
    label: 'About how much of the wall or ceiling does it cover?',
    help: '15 sheets of printer paper cover about 10 sq ft.',
    choices: [
      { label: 'Under 10 sq ft', value: 5 },
      { label: '10 to under 30 sq ft', value: 15 },
      { label: '30 sq ft or more', value: 35 },
      { label: 'Not sure', value: null },
    ],
  },
  mold_area_aggregate_sqft: {
    label: 'Adding up every hallway and room of the shared area, about how much mold is there?',
    choices: [
      { label: 'Under 50 sq ft', value: 25 },
      { label: '50 sq ft or more', value: 55 },
      { label: 'Not sure', value: null },
    ],
  },
  mold_on_tile_grout_caulk_only: {
    label: 'Is the mold only on the surface of tile, grout or caulk?',
    choices: [
      { label: 'Yes, only there', value: true },
      { label: 'No, it is on the wall or ceiling too', value: false },
    ],
  },
  hhw_problem: {
    label: "What's the problem?",
    choices: [
      { label: "The hot water isn't hot", value: 'hot_water' },
      { label: 'The apartment is too cold', value: 'heat' },
    ],
  },
  window_problem: {
    label: "What's wrong with the window?",
    choices: [
      { label: 'A window guard is missing or broken', value: 'guard' },
      { label: 'Glass, frame or lock is broken', value: 'glass_or_lock' },
      { label: 'Bars or a gate on the window', value: 'bars' },
    ],
  },
  water_temp_f: {
    label: 'Run the hot tap for a minute. What does a thermometer read?',
    help: "No thermometer? You can still report it to 311. An HPD inspector measures it.",
  },
  indoor_temp_f: {
    label: 'What does a thermometer read in the coldest room? Not the kitchen or bathroom.',
    help: "No thermometer? You can still report it to 311. An HPD inspector measures it.",
  },
  written_request: { label: 'Have you asked your landlord in writing for window guards?' },
  no_heat: {
    label: 'Is there no heat at all?',
    choices: [
      { label: 'No heat at all', value: true },
      { label: 'Some heat, not enough', value: false },
    ],
  },
  no_hot_water: {
    label: 'Is there no hot water at all?',
    choices: [
      { label: 'No hot water at all', value: true },
      { label: 'Warm, not hot', value: false },
    ],
  },
}

// facts_used on the notice card: the tenant's own answers, in words.
export const FACT_LABELS: Record<string, { label: string; unit: string; prefix?: string }> = {
  water_temp_f: { label: 'Your reading', unit: '°F' },
  indoor_temp_f: { label: 'Your reading', unit: '°F' },
  mold_area_sqft: { label: 'Mold area', unit: ' sq ft', prefix: 'about ' },
}

// A rule's scenario as a card title: "tap water below 120 F, daytime" → "Tap water below 120°F, daytime".
export function scenarioTitle(scenario: string | undefined, fallback: string): string {
  if (!scenario) return fallback
  const s = scenario.replace(/(\d+) F\b/g, '$1°F').replace(/\bmould\b/gi, 'mold')
  return s.charAt(0).toUpperCase() + s.slice(1)
}

// "That sounds like …"
const PROBLEM_PHRASE: Record<string, string> = {
  'heat-hot-water': 'a heat or hot water problem',
  mold: 'mold',
  leak: 'a leak',
  'peeling-paint': 'peeling paint',
  'wall-ceiling-damage': 'damage to a wall or ceiling',
  pests: 'pests',
  'smoke-co-detector': 'a problem with a smoke or carbon monoxide detector',
  window: 'a problem with a window or window guard',
}

const NUMBER_WORD: Record<number, string> = { 2: 'two', 3: 'three', 4: 'four' }

export const AGENT = {
  intro: (type: string, photo = false) =>
    `That ${photo ? 'looks' : 'sounds'} like ${PROBLEM_PHRASE[type] ?? 'a problem in your home'}. A few questions, so I can check what the law says about your situation.`,
  more: 'One more thing, so I can check the law.',
  nothingFound:
    "That doesn't sound like one of the eight problems I can check. You can ask it as a question, or pick the problem yourself.",
  needAddress:
    "Before I can tell you the deadline, I need your address. I'll look up your building in the city's records, including who owns it and any open violations.",
  nothingInPhoto:
    "I don't see one of the eight problems I can check in this photo. Describe it in a few words, or pick the problem yourself.",
  pick: 'Which of these is it?',
  // NothingFound.dc.html. True: an issue is saved only once the tenant confirms its problem.
  saidNo: "Got it. Nothing has been saved. If something else is wrong, describe it and I'll check that instead.",
  skippedBuilding: 'Going on without building facts.',
  // SeveralProblems.dc.html, for a description rather than a photo.
  several: (n: number, photo = false) =>
    `That ${photo ? 'looks' : 'sounds'} like ${NUMBER_WORD[n] ?? n} problems. Confirm each one, and I'll check them separately.`,
  opened: "I've opened a separate issue for each problem.",
}

// The problem types for "Pick the problem yourself", in the order a tenant reads them.
export const PICK_ORDER = [
  'heat-hot-water',
  'leak',
  'mold',
  'pests',
  'peeling-paint',
  'wall-ceiling-damage',
  'window',
  'smoke-co-detector',
]

// The facts a decision used, as the "Decided by rule" line lists them. The API's labels are the fact names.
export const RULE_FACT_LABELS: Record<string, string> = {
  hour: 'Time',
  heat_season: 'Heat season',
  outside_temp_f: 'Outside temperature',
  indoor_temp_f: 'Indoor reading',
  water_temp_f: 'Hot water reading',
  anti_scald_valve: 'Anti-scald valve',
  no_hot_water: 'No hot water at all',
  hhw_problem: 'Problem',
  no_heat: 'No heat at all',
  mold_area_sqft: 'Mold area',
  mold_area_aggregate_sqft: 'Mold area, all shared areas',
  mold_on_tile_grout_caulk_only: 'Only on tile, grout or caulk',
  location: 'Where it is',
  building_kind: 'Building type',
  year_built: 'Year built',
  child_under_6_resides: 'Child under 6 lives here',
  child_10_or_under: 'Child 10 or under in the apartment',
  child_10_or_under_in_building: 'Child 10 or under in the building',
  written_request: 'Asked in writing for guards',
  window_fire_escape_access: 'Opens onto a fire escape',
  pest: 'Pest',
  device: 'Detector',
  leak_source: 'Where the leak comes from',
  window_problem: 'Problem',
}

// The window problem on the "Decided by rule" line, however the tenant gave it.
export const WINDOW_PROBLEM: Record<string, string> = {
  guard: 'Window guard',
  glass_or_lock: 'Glass, frame or lock',
  bars: 'Bars or a gate',
}

// Photos as evidence (Evidence.dc.html, Errors.dc.html; glossary: "evidence", never "proof"). The board says "for
// your case file"; the case file doesn't include photos yet (Phase 3), so this says "for your records".
export const EVIDENCE = {
  title: 'Evidence',
  privacy:
    'Photos here keep the date, time and place they were taken, for your records. If the AI reads a photo, its copy has the location removed.',
  none: 'No photos yet. A photo with the date on it helps show how long the problem has lasted.',
  matches: "Photo's location matches your address",
  doesNotMatch: "Photo's location doesn't match your address",
  noDate: 'No date in this file.',
  enterDate: 'Date you entered: when was it taken or sent?',
  takePhoto: 'Take a photo',
  library: 'Choose from library',
  keepOriginals: 'Keep the originals on your phone too. A court may ask for them.',
  saved: 'Saved as evidence.',
  seeAll: 'See your evidence',
  see: (n: number) => (n === 1 ? 'See your evidence (1 photo)' : `See your evidence (${n} photos)`),
  yourPhoto: 'Your photo',
  titleLabel: 'What the photo shows',
  openFull: 'Open the full photo',
  saving: 'Saving the photo as evidence',
}

// The weak-photo note (build-spec component 11, Errors.dc.html).
export const PHOTO_QUALITY = {
  title: 'Good enough to check, weak as evidence',
  better: 'Add a better photo',
  keepOriginal: 'Keep the original photo on your phone too. A court may ask for it.',
  added: 'A newer photo is in your evidence.',
}

// Waiting steps for a photo report (Waiting.dc.html).
export const PHOTO_STEPS = ['Photo saved as evidence', 'Looking for problems in the photo']

// "311 and the letter" (build-spec components 12–15, Letter.dc.html, Tracking.dc.html; Task 017). Sources for the
// wording that says what to do, all listed in data/process/manifest.jsonl:
// - order: landlord first, then 311. HPD's heat and hot water page [proc-hpd-heat-hot-water] ("contact your landlord
//   first … If your landlord is unresponsive, file a complaint by: Calling 311") and 311's heat article
//   [proc-311-heat-hot-water-complaint]; for every problem, step A1 in data/problem-map/escalation.md;
// - 311 sends it to HPD, keep the service request number: step A2 [proc-hpd-code-guide-what-to-expect];
// - proof of delivery: step B1 [proc-dhcr-fact-sheet-14; proc-court-hp-starting] and the API's letter note;
// - an HP action asks the court to order the repair: escalation.md's HP action details [proc-court-hp-starting].
export const LETTER = {
  title: '311 and the letter',
  order: "HPD and 311 both say to contact your landlord first. If that doesn't get it fixed, report it to 311.",
  letterHeading: 'A letter to your landlord',
  name: 'Your name',
  apartment: 'Apartment',
  availability: 'When can the landlord come to fix it?',
  availabilityPlaceholder: 'Weekdays after 6 p.m., weekends',
  // HPD: the letter "asks for the repairs to be made by a certain date" [proc-hpd-tenants-rights-and-responsibilities]
  fixBy: 'Ask for the repair by',
  fixByHint: 'HPD suggests asking for the repair by a certain date.',
  mailing: 'Where should it go?',
  mailingHint: 'Use the address where you send your rent, or the managing agent HPD lists for your building.',
  mailingFromHpd: (name: string) => `Filled in from HPD's registration: ${name}, the managing agent.`,
  mailingPlaceholder: "Landlord's mailing address",
  fill: 'Fill in the letter',
  refill: 'Fill in the letter again',
  refillNote: 'Your edits to the letter will be replaced.',
  changeDetails: 'Change the details',
  letterLabel: 'Letter to your landlord',
  draft: 'Draft',
  yourLetter: "Read it before you send it. It's your letter.",
  blanks: 'Fill in the parts in square brackets before you send it.',
  edit: 'Edit',
  save: 'Save',
  cancel: 'Cancel',
  copy: 'Copy',
  pdf: 'PDF',
  pdfHint: 'PDF opens the print dialog. Choose "Save as PDF" there.',
  deliveryTitle: 'Send it so you can show it arrived',
  // HPD, ABCs of Housing: "Send written notification through certified mail, with a return receipt requested, or via
  // email" [proc-hpd-abcs-of-housing-tenants] (Task 020)
  delivery: 'Send it by certified mail with a return receipt, or by email. HPD accepts both. Keep a copy, and the receipt or the sent email.',
  notSent: 'Not sent yet',
  sent: 'I sent it',
  sentAsk: 'When did you send it, and how?',
  sentOn: 'Date sent',
  methods: ['Certified mail', 'Mail with tracking', 'Regular mail', 'By hand', 'Email'],
  sentLine: (date: string, method: string) => `Sent ${date}, ${method.toLowerCase()}`,
  change: 'Change',
  draftFailed: "The letter couldn't be filled in just now. Try again.",
  report311Heading: 'Report it to 311',
  why311: "311 sends it to HPD, the city's housing agency, which can inspect. Keep the service request number.",
  textFor311: 'Copy this text, then call or report it online.',
  copyText: 'Copy text',
  call311: 'Call 311',
  online311: '311 online',
  online311Url: 'https://portal.311.nyc.gov/', // data/README.md
  opens311Page: (title: string) => `311 online opens 311's page: ${title}.`,
  notReported: 'Not yet',
  reported: 'I reported it',
  reportedOn: 'Date you reported it',
  number: 'Your 311 service request number',
  numberPlaceholder: "It's in the text or email 311 sends you",
  reportedLine: (date: string) => `Reported to 311 on ${date}`,
  saveNumber: 'Save the number',
}

export const TIMELINE = {
  title: 'Where your issue stands',
  now: 'Now',
  letter: 'Letter to your landlord',
  letterNotWritten: 'Not written yet',
  letterNotSent: 'Written, not sent yet',
  report: 'Report it to 311',
  reported: 'Reported to 311',
  notReported: 'Not reported yet',
  addNumber: 'Add your 311 number',
  waiting: 'Waiting for HPD to inspect',
  daysSince: (n: number) => (n === 0 ? 'You reported it today' : n === 1 ? '1 day since your 311 complaint' : `${n} days since your 311 complaint`),
  court: "If it isn't fixed: Housing Court",
  courtDetail: 'An HP action asks a judge to order the repair.',
  open: '311 and the letter',
}

// The notice's buttons, in the glossary's words.
export const ACT = { letter: 'Draft the letter', report311: 'Report it to 311' }
