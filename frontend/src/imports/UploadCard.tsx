import { useRef, useState } from 'react'
import { useNavigate } from 'react-router'

import { useToast } from '../components/Toasts'
import { t } from '../i18n/he'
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
        toast.success(t.imports.uploaded(file.name, res.published, res.invalid))
        navigate(`/imports/${res.batch_id}`)
      },
    })
  }

  const error = localError ?? (upload.error as Error | null)?.message

  return (
    <section className="card">
      <div className="card-head">
        <h2>{t.imports.uploadTitle}</h2>
        <span className="faint">{t.imports.uploadHint}</span>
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
          <strong>{t.imports.dragHere}</strong> {t.imports.or}
        </p>
        <button
          type="button"
          className="btn btn-primary"
          disabled={upload.isPending}
          onClick={() => inputRef.current?.click()}
        >
          {upload.isPending ? (
            <>
              <span className="spinner" aria-hidden /> {t.imports.uploading}
            </>
          ) : (
            t.imports.chooseFile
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
