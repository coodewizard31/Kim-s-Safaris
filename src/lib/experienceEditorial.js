export function editorial(safari) {
  const name = safari.name || ''
  if (/gedi.*mida|mida.*gedi/i.test(name)) return {town:'Watamu',interest:'Nature',rank:7}
  if (/mambrui/i.test(name)) return {town:'North of Malindi',interest:'Nature',rank:8}
  if (/malindi.*heritage|heritage.*malindi/i.test(name)) return {town:'Malindi',interest:'Heritage',rank:9}
  if (/arabuko[ -]?sokoke/i.test(name)) return {town:'Coastal forest',interest:'Nature',rank:10}
  if (/mida/i.test(name)) return {town:'Watamu',interest:'Nature',rank:0}
  if (/gedi|gede/i.test(name)) return {town:'Watamu',interest:'Heritage',rank:1}
  if (/safari\s*blue|blue\s*safari/i.test(name)) return {town:'Watamu',interest:'Ocean',rank:2}
  if (/vasco/i.test(name)) return {town:'Malindi',interest:'Heritage',rank:3}
  if (/falconry/i.test(name)) return {town:'Malindi',interest:'Nature',rank:4}
  if (/snake/i.test(name)) return {town:'Watamu',interest:'Nature',rank:5}
  if (/marafa|hell.?s kitchen/i.test(name)) return {town:'Inland from Malindi',interest:'Nature',rank:6}
  return {town:safari.departure_location || 'Arranged with Kim',interest:safari.category === 'wildlife_safari' ? 'Wildlife' : 'Coastal',rank:10}
}
