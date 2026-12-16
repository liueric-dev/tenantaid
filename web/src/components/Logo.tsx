export function Logo({ size = 28 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden="true">
      <rect width="32" height="32" rx="4" fill="#2e6a4e" />
      <path d="M8 15 16 8l8 7v9H8z" fill="none" stroke="#f2f5f2" strokeWidth="2.4" strokeLinejoin="round" />
      <path d="m12.5 18.5 2.6 2.6 4.6-5" fill="none" stroke="#f2f5f2" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}
