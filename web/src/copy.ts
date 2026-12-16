// Fixed wording, from the copy glossary in docs/frontend/build-spec.md section 5. Change it there first.

export const DISCLAIMER = 'Information from NYC housing law, not legal advice.'
export const NEVER_CONTACTS = 'TenantAid never contacts your landlord or 311 for you.'
// "Gas smell, sparks or a ceiling coming down? Call 911." The 911 is a link, so the line is split around it.
export const EMERGENCY_BEFORE = 'Gas smell, sparks or a ceiling coming down? Call '
export const EMERGENCY_AFTER = '.'
// The same numbers as pipeline.LEGAL_AID / REFERRAL in the API.
export const LEGAL_HELP =
  'A free tenant lawyer can look at your situation: Legal Aid Society 212-577-3300, or Legal Services NYC 917-661-4500, or call 311 and ask for the Tenant Helpline.'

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
