import { existsSync } from 'node:fs'
import test from 'node:test'
import assert from 'node:assert/strict'
import { vehicles, vehicleOptions, validVehicle } from '../src/lib/vehicles.js'

test('transport preferences retain the existing API vehicle identifiers', () => {
  assert.deepEqual(vehicles.map(({ id }) => id), ['toyota-aqua', 'toyota-wish', 'toyota-noah', 'bus'])
  for (const { id } of vehicleOptions) assert.equal(validVehicle(id), id)
})
test('unknown transport preferences fall back to assistance', () => {
  for (const value of [null, undefined, '', 'unknown', '<script>', 'TOYOTA-NOAH']) assert.equal(validVehicle(value), 'help-me-choose')
})
test('vehicle images exist with exact filename case and seating matches user confirmation', () => {
  assert.deepEqual(vehicles.map(v => v.capacity), ['5 seats', '7 seats', '7 seats', 'Based on the number of customers'])
  for (const vehicle of vehicles) {
    assert.ok(existsSync(new URL(`../public${vehicle.image}`, import.meta.url)))
    assert.ok(vehicle.name && vehicle.description)
  }
})
