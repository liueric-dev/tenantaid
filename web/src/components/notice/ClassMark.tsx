// The class letter. Colour means hazard level and nothing else, and the letter always carries the meaning too.
const SOLID: Record<string, string> = { A: 'bg-class-a', B: 'bg-class-b', C: 'bg-class-c' }
const OUTLINE: Record<string, string> = {
  A: 'border-class-a text-class-a',
  B: 'border-class-b text-class-b-text',
  C: 'border-class-c text-class-c-text',
}

export function ClassMark({ cls, size = 64 }: { cls: string; size?: number }) {
  return (
    <div
      role="img"
      aria-label={`Class ${cls}`}
      style={{ width: size, height: size }}
      className={`flex flex-none flex-col items-center justify-center rounded-md text-sheet ${SOLID[cls] ?? 'bg-ink-soft'}`}
    >
      <span className="text-[36px] leading-none font-extrabold">{cls}</span>
      <span className="mt-0.5 text-[11px] font-bold">Class</span>
    </div>
  )
}

// HPD's inspector picks the class: the letters it could be.
export function ClassOptions({ classes }: { classes: string[] }) {
  return (
    <div role="img" aria-label={`Class ${classes.join(', ')}`} className="grid size-16 flex-none grid-cols-3 gap-[3px]">
      {classes.map((c) => (
        <span key={c} className={`flex items-center justify-center rounded border-2 text-[15px] font-extrabold ${OUTLINE[c] ?? ''}`}>
          {c}
        </span>
      ))}
    </div>
  )
}

// No class: tenant's duty, no violation, or not settled ("?").
// `stamp`: not a violation, in the stamp green (Outcomes.dc.html); otherwise grey.
export function NeutralMark({ children, tone = 'grey' }: { children: React.ReactNode; tone?: 'grey' | 'stamp' }) {
  const colour = tone === 'stamp' ? 'bg-stamp-tint text-stamp-dark' : 'bg-[#e8ecea] text-ink-soft'
  return (
    <div aria-hidden className={`flex size-16 flex-none items-center justify-center rounded-md text-[28px] font-extrabold ${colour}`}>
      {children}
    </div>
  )
}
