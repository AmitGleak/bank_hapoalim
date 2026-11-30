import { describe, expect, it } from 'vitest'

import { checkUploadFile } from '../imports/api'
import { groupByBatch, isInFlight, type Deposit, type DepositDetail } from './api'

const dep = (deposit_id: string, batch_id: string) => ({ deposit_id, batch_id }) as Deposit

describe('groupByBatch', () => {
  it('groups pending deposits by import batch, keeping order', () => {
    const groups = groupByBatch([dep('D1', 'a'), dep('D2', 'b'), dep('D3', 'a')])
    expect(groups.map((g) => [g.batchId, g.deposits.map((d) => d.deposit_id)])).toEqual([
      ['a', ['D1', 'D3']],
      ['b', ['D2']],
    ])
  })
})

describe('isInFlight', () => {
  const detail = (status: string, attempts: string[]) =>
    ({ status, attempts: attempts.map((s) => ({ status: s })) }) as unknown as DepositDetail

  it('is true while processing or an attempt is queued/running', () => {
    expect(isInFlight(detail('PROCESSING', []))).toBe(true)
    expect(isInFlight(detail('FAILED', ['DONE', 'QUEUED']))).toBe(true)
    expect(isInFlight(detail('COMPLETED', ['DONE']))).toBe(false)
    expect(isInFlight(undefined)).toBe(false)
  })
})

describe('checkUploadFile', () => {
  const file = (name: string, size: number) => new File([new Uint8Array(size)], name)

  it('accepts .xlsx files up to 5 MB', () => {
    expect(checkUploadFile(file('deposits.xlsx', 100))).toBeNull()
    expect(checkUploadFile(file('DEPOSITS.XLSX', 100))).toBeNull()
  })

  it('rejects other types, empty and oversized files', () => {
    expect(checkUploadFile(file('deposits.csv', 100))).toMatch(/\.xlsx/)
    expect(checkUploadFile(file('deposits.xlsx', 0))).toMatch(/empty/)
    expect(checkUploadFile(file('deposits.xlsx', 5 * 1024 * 1024 + 1))).toMatch(/5 MB/)
  })
})
