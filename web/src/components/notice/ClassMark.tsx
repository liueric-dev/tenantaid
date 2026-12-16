// The class letter. Colour means hazard level and nothing else, and the letter always carries the meaning too.
const SOLID: Record<string, string> = { A: 'bg-class-a', B: 'bg-class-b', C: 'bg-class-c' }
const OUTLINE: Record<string, string> = {
  A: 'border-class-a text-class-a',
  B: 'border-class-b text-class-b-text',
  C: 'border-class-c text-class-c-text',
}

// `compact`: the 42px mark on an issue row, the letter alone.
export function ClassMark({ cls, compact = false }: { cls: string; compact?: boolean }) {
  return (
    <span
      role="img"
      aria-label={`Class ${cls}`}
      className={`flex flex-none flex-col items-center justify-center rounded-md text-sheet ${compact ? 'size-[42px]' : 'size-16'} ${
        SOLID[cls] ?? 'bg-ink-soft'
      }`}
    >
      <span className={`leading-none font-extrabold ${compact ? 'text-[22px]' : 'text-[36px]'}`}>{cls}</span>
      {!compact && <span className="mt-0.5 text-[11px] font-bold">Class</span>}
    </span>
  )
}

// HPD's inspector picks the class: the letters it could be.
export function ClassOptions({ classes, compact = false }: { classes: string[]; compact?: boolean }) {
  return (
    <span
      role="img"
      aria-label={`Class ${classes.join(', ')}`}
      className={`grid flex-none grid-cols-3 ${compact ? 'size-[42px] gap-0.5' : 'size-16 gap-[3px]'}`}
    >
      {classes.map((c) => (
        <span
          key={c}
          className={`flex items-center justify-center border-2 font-extrabold ${compact ? 'rounded-[3px] text-[11px]' : 'rounded text-[15px]'} ${OUTLINE[c] ?? ''}`}
        >
          {c}
        </span>
      ))}
    </span>
  )
}

// No class: tenant's duty, no violation, or not settled ("?").
// `stamp`: not a violation, in the stamp green (Outcomes.dc.html); otherwise grey.
export function NeutralMark({
  children,
  tone = 'grey',
  compact = false,
}: {
  children: React.ReactNode
  tone?: 'grey' | 'stamp'
  compact?: boolean
}) {
  const colour = tone === 'stamp' ? 'bg-stamp-tint text-stamp-dark' : 'bg-[#e8ecea] text-ink-soft'
  const size = compact ? 'size-[42px] text-[20px]' : 'size-16 text-[28px]'
  return (
    <span aria-hidden className={`flex flex-none items-center justify-center rounded-md font-extrabold ${size} ${colour}`}>
      {children}
    </span>
  )
}
