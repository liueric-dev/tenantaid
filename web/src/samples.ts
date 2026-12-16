// Photos from data/media/samples (their licences allow redistribution; credits as in data/media/samples/CREDITS.md).
export type Sample = { id: string; label: string; credit: string; source: string }

export const SAMPLES: Sample[] = [
  {
    id: 'med-0126',
    label: 'Mold on a ceiling',
    credit: '"Mold on Ceiling on House on Dublin Street New Orleans after Katrina" by Infrogmation, CC BY 3.0',
    source: 'https://commons.wikimedia.org/wiki/File:Mold_on_Ceiling_on_House_on_Dublin_Street_New_Orleans_after_Katrina.jpg',
  },
  {
    id: 'med-0639',
    label: 'Leak through a light',
    credit: '"bathroom ceiling waterfall" by Keith Watson, CC BY-SA 2.0',
    source: 'https://www.flickr.com/photos/62526061@N00/1499628',
  },
  {
    id: 'med-0655',
    label: 'Peeling paint',
    credit: '"Flaking Paint" by Editor B, CC BY 2.0',
    source: 'https://www.flickr.com/photos/11018968@N00/2280374318',
  },
  {
    id: 'med-0046',
    label: 'Signs of mice',
    credit: 'Photo by Havang(nl), CC0',
    source: 'https://commons.wikimedia.org/wiki/File:A_clothes_peg_closing_a_bag_does_not_avoid_rodents_to_open_it..JPG',
  },
  {
    id: 'med-0555',
    label: 'Missing smoke detector',
    credit: '"Smoke Detector?" by Fuzzy Gerdes, CC BY 2.0',
    source: 'https://www.flickr.com/photos/62616836@N00/4037837649',
  },
  {
    id: 'med-0254',
    label: 'Cracked wall',
    credit: '"Cracked wall" by árticotropical, CC BY 2.0',
    source: 'https://www.flickr.com/photos/8581973@N02/521943309',
  },
]

export const DEMO_ADDRESSES = [
  { address: '39-06 114th Street, Queens', label: 'Queens, 70 units' },
  { address: '122 West 167th Street, Bronx', label: 'Bronx, built 1929' },
  { address: '466 Columbia Street, Brooklyn', label: 'NYCHA, Brooklyn' },
]

export async function sampleFile(s: Sample): Promise<File> {
  const res = await fetch(`/samples/${s.id}.jpg`)
  const blob = await res.blob()
  return new File([blob], `${s.id}.jpg`, { type: 'image/jpeg' })
}
