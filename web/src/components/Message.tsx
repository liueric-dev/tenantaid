// Component 4: the tenant's words in a bubble on the right; the agent's on the left, with no bubble.
export function Message({ role, text }: { role: 'tenant' | 'agent'; text: string }) {
  if (role === 'tenant') {
    return (
      <p className="max-w-[280px] self-end whitespace-pre-wrap rounded-[14px_14px_4px_14px] bg-user-bubble px-3.5 py-2.5 text-[15px] leading-[1.45]">
        {text}
      </p>
    )
  }
  return <p className="max-w-[330px] whitespace-pre-wrap text-[15px] leading-normal">{text}</p>
}
