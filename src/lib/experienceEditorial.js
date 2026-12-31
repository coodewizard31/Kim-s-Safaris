export function editorial(safari) {
  const name = safari.name || ''
  if (/mida/i.test(name)) return {town:'Watamu',interest:'Nature',rank:0}
  if (/gedi|gede/i.test(name)) return {town:'Watamu',interest:'Heritage',rank:1}
  if (/safari\s*blue|blue\s*safari/i.test(name)) return {town:'Watamu',interest:'Ocean',rank:2}
  if (/vasco/i.test(name)) return {town:'Malindi',interest:'Heritage',rank:3}
  if (/falconry/i.test(name)) return {town:'Malindi',interest:'Nature',rank:4}
  if (/snake/i.test(name)) return {town:'Watamu',interest:'Nature',rank:5}
  if (/marafa|hell.?s kitchen/i.test(name)) return {town:'Inland from Malindi',interest:'Nature',rank:6}
  return {town:safari.departure_location || 'Arranged with Kim',interest:safari.category === 'wildlife_safari' ? 'Wildlife' : 'Coastal',rank:10}
}
