import { useRef } from 'react'

// A hidden file input opened by a visible button. `camera` opens the phone's camera straight away ("Take a
// photo"); without it the phone offers the camera or the library.
export function usePhotoInput(onFile: (file: File) => void, camera = false) {
  const ref = useRef<HTMLInputElement>(null)
  const input = (
    <input
      ref={ref}
      type="file"
      accept="image/*"
      capture={camera ? 'environment' : undefined}
      hidden
      onChange={(e) => {
        const f = e.target.files?.[0]
        if (f) onFile(f)
        e.target.value = ''
      }}
    />
  )
  return { open: () => ref.current?.click(), input }
}
