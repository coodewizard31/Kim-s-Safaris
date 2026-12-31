import test from 'node:test'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { coastalHero, experienceImage } from '../src/lib/experienceImage.js'
test('experience imagery follows names rather than environment-specific database IDs', async () => {
  for (const [name,file] of [['Gedi Ruins & Mida Creek','gedi-ruins'],['Mambrui Dunes & Marafa','marafa'],['Malindi Heritage','vasco-da-gama'],['Arabuko-Sokoke Forest','gedi-ruins'],['Gedi Ruins','gedi-ruins'],['Gede Ruins','gedi-ruins'],['Mida Creek','mida-creek'],['Safari Blue','safari-blue'],['Vasco da Gama Pillar','vasco-da-gama'],['Falconry of Malindi','falconry-malindi'],['Watamu Snake Farm','watamu-snake-farm'],["Marafa Hell’s Kitchen",'marafa']]) {
    const image=experienceImage({id:Math.random(),name})
    assert.equal(image.src,`/images/coastal/${file}.jpg`)
    assert.match(image.alt,/Illustrative/)
    const data=await readFile(new URL(`../public${image.src}`,import.meta.url))
    assert.equal(data.readUInt16BE(0),0xffd8)
    assert.ok(data.length < 700000)
  }
  assert.deepEqual(experienceImage({name:'New coastal experience'}),coastalHero)
  assert.equal(experienceImage({name:'New safari',category:'wildlife_safari'}).src,'/images/safari-hero.webp')
})
