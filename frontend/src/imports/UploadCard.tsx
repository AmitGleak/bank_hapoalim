import { useRef, useState } from 'react'
import { useNavigate } from 'react-router'

import { useToast } from '../components/Toasts'
import { plural } from '../lib/format'
import { checkUploadFile, useUpload } from './api'

export function UploadCard() {
  const upload = useUpload()
  const navigate = useNavigate()
  const toast = useToast()
  const inputRef = useRef<HTMLInputElement>(null)
  const [dragOver, setDragOver] = useState(false)
  const [localError, setLocalError] = useState<string | null>(null)

  function submit(file: File | undefined) {
    if (!file) return
    const problem = checkUploadFile(file)
    setLocalError(problem)
    upload.reset()
    if (problem) return
    upload.mutate(file, {
      onSuccess: (res) => {
        toast.success(
          `${file.name}: ${plural(res.published, 'row')} sent for processing, ${plural(res.invalid, 'invalid row')}.`,
        )
        navigate(`/imports/${res.batch_id}`)
      },
    })
  }

  const error = localError ?? (upload.error as Error | null)?.message

  return (
    <section className="card">
      <div className="card-head">
        <h2>Upload deposits</h2>
        <span className="faint">Excel .xlsx with a "Deposits" sheet · max 5 MB</span>
      </div>
      <div
        className={`dropzone${dragOver ? ' over' : ''}`}
        onDragOver={(e) => {
          e.preventDefault()
          setDragOver(true)
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={(e) => {
          e.preventDefault()
          setDragOver(false)
          submit(e.dataTransfer.files[0])
        }}
      >
        <p>
          <strong>Drag a file here</strong> or
        </p>
        <button
          type="button"
          className="btn btn-primary"
          disabled={upload.isPending}
          onClick={() => inputRef.current?.click()}
        >
          {upload.isPending ? (
            <>
              <span className="spinner" aria-hidden /> Uploading…
            </>
          ) : (
            'Choose file'
          )}
        </button>
        <input
          ref={inputRef}
          type="file"
          accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
          hidden
          data-testid="file-input"
          onChange={(e) => {
            submit(e.target.files?.[0])
            e.target.value = '' // allow re-selecting the same file
          }}
        />
      </div>
      {error && (
        <div className="alert alert-error" role="alert" style={{ marginTop: 14 }}>
          {error}
        </div>
      )}
    </section>
  )
}
