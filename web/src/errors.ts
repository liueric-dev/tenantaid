import { ApiError } from './api'

// What the tenant reads when a call fails. Never the API's raw text for a 503: it can name a library or an error
// class ("…did not respond (ReadTimeout)"). The full set of error screens is build step 9 (build-spec component 20).
export type Friendly = { message: string; retry: boolean; pickYourself: boolean }

export function friendlyError(err: unknown): Friendly {
  const status = err instanceof ApiError ? err.status : -1
  if (status === 0) return { message: "You're offline, or TenantAid couldn't be reached. Try again when you're connected.", retry: true, pickYourself: false }
  if (status === 503 && err instanceof ApiError && err.retryAfter)
    return { message: 'TenantAid has reached its limit for today. Call 311 to report it now, or try again tomorrow.', retry: false, pickYourself: true }
  if (status === 503) return { message: "The checking service didn't answer. Try again, or pick the problem yourself.", retry: true, pickYourself: true }
  if (status === 429) return { message: "You've reached the limit for now. Call 311 to report it now, or try again later.", retry: false, pickYourself: true }
  // These come with a sentence written for the tenant (415: not a photo; 400: too long; 404: no such address).
  if (err instanceof ApiError && [400, 404, 413, 415].includes(status)) return { message: err.message, retry: false, pickYourself: false }
  return { message: 'Something went wrong on our side. Try again.', retry: true, pickYourself: false }
}
