
import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router';
import {
  ArrowLeft, Camera, CheckCircle2, Clock3, Mic, MicOff,
  Send, ShieldCheck, Trash2,
} from 'lucide-react';

import { useServices } from '../../app/providers/AppProviders';
import { APP_CONFIG } from '../../config/constants';
import { Button, Card } from '../../components/ui';
import { ErrorBanner, LoadingState } from '../../components/common';
import type { Listing, HoldingState } from '../../types';
import './speak-to-list.css';

const MAX_PHOTOS = 5;
const MAX_PHOTO_SIZE = 10 * 1024 * 1024;

export function SpeakToListPage() {
  const services = useServices();
  const navigate = useNavigate();

  const [listing, setListing] = useState<Listing | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [message, setMessage] = useState('');
  const [photos, setPhotos] = useState<File[]>([]);
  const [previews, setPreviews] = useState<string[]>([]);
  const [dishName, setDishName] = useState('');
  const [plates, setPlates] = useState('100');
  const [holdingState, setHoldingState] = useState<HoldingState>('HOT');
  const [cookedAtUnknown, setCookedAtUnknown] = useState(false);
  const [reason, setReason] = useState('');
  const [recording, setRecording] = useState(false);
  const [audioRecorder, setAudioRecorder] = useState<MediaRecorder | null>(null);

  const loadDraft = useCallback(async () => {
    setLoading(true);
    setError(null);

    try {
      const draft = await services.listings.createDraft();
      setListing(draft);
      setPlates(String(draft.plates || 100));
      setHoldingState(draft.holdingState ?? 'HOT');
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, [services]);

  useEffect(() => {
    void loadDraft();
  }, [loadDraft]);

  useEffect(() => {
    return () => {
      previews.forEach((url) => URL.revokeObjectURL(url));
    };
  }, [previews]);

  const updatePhotos = (files: FileList | null) => {
    if (!files) return;

    const selected = Array.from(files);
    const valid = selected.filter(
      (file) => file.type.startsWith('image/') && file.size <= MAX_PHOTO_SIZE,
    );

    if (valid.length !== selected.length) {
      setError(new Error('Choose image files smaller than 10 MB each.'));
    } else {
      setError(null);
    }

    const combined = [...photos, ...valid].slice(0, MAX_PHOTOS);
    setPhotos(combined);
    setPreviews(combined.map((file) => URL.createObjectURL(file)));
  };

  const removePhoto = (index: number) => {
    const next = photos.filter((_, i) => i !== index);
    setPhotos(next);
    setPreviews(next.map((file) => URL.createObjectURL(file)));
  };

  const uploadFile = async (
    file: File,
    kind: 'PHOTO' | 'AUDIO',
  ): Promise<string> => {
    if (!listing) throw new Error('Your draft is not ready.');

    const upload = await services.listings.presignUpload({
      kind,
      listingId: listing.listingId,
      contentType: file.type || 'application/octet-stream',
    });

    if (!APP_CONFIG.useMockApi) {
      const response = await fetch(upload.url, {
        method: 'PUT',
        headers: { 'Content-Type': file.type },
        body: file,
      });

      if (!response.ok) {
        throw new Error('File upload failed. Please try again.');
      }
    }

    return upload.key;
  };

  const submitText = async () => {
    if (!listing || !message.trim()) return;

    setBusy(true);
    setError(null);

    try {
      const updated = await services.listings.submitVoiceTurn(
        listing.listingId,
        { text: message.trim() },
      );

      setListing(updated);
      setMessage('');
      setDishName(updated.dishes[0]?.name ?? '');
      setPlates(String(updated.plates || 100));
      setHoldingState(updated.holdingState ?? 'HOT');
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  const startRecording = async () => {
    try {
      if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
        throw new Error('Audio recording is not supported by this browser.');
      }

      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      const chunks: BlobPart[] = [];

      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) chunks.push(event.data);
      };

      recorder.onstop = async () => {
        stream.getTracks().forEach((track) => track.stop());

        try {
          setBusy(true);
          const audio = new Blob(chunks, {
            type: recorder.mimeType || 'audio/webm',
          });
          const file = new File([audio], 'food-intake.webm', {
            type: audio.type,
          });
          const audioKey = await uploadFile(file, 'AUDIO');

          if (!listing) return;

          const updated = await services.listings.submitVoiceTurn(
            listing.listingId,
            { audioKey },
          );

          setListing(updated);
          setDishName(updated.dishes[0]?.name ?? '');
          setPlates(String(updated.plates || 100));
        } catch (err) {
          setError(err);
        } finally {
          setBusy(false);
          setRecording(false);
          setAudioRecorder(null);
        }
      };

      setAudioRecorder(recorder);
      recorder.start();
      setRecording(true);
    } catch (err) {
      setError(err);
    }
  };

  const stopRecording = () => {
    if (audioRecorder?.state === 'recording') {
      audioRecorder.stop();
    }
  };

  const saveReview = async () => {
    if (!listing) return;

    const quantity = Number(plates);

    if (!Number.isInteger(quantity) || quantity < 1) {
      setError(new Error('Enter a valid number of plates.'));
      return;
    }

    if (!dishName.trim()) {
      setError(new Error('Please enter at least one food name.'));
      return;
    }

    setBusy(true);
    setError(null);

    try {
      const dishes = listing.dishes.length
        ? listing.dishes.map((dish, index) =>
            index === 0 ? { ...dish, name: dishName.trim() } : dish,
          )
        : [{
            name: dishName.trim(),
            foodCategories: ['OTHER' as const],
            holdingState,
            diet: 'VEG' as const,
            allergens: [],
            indivisible: false,
            plates: quantity,
          }];

      const updated = await services.listings.patchListing(
        listing.listingId,
        {
          plates: quantity,
          holdingState,
          cookedAtUnknown,
          dishes,
          photoKeys: listing.photoKeys,
        },
      );

      setListing(updated);
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  const submitListing = async () => {
    if (!listing) return;

    if (photos.length === 0 && listing.photoKeys.length === 0) {
      setError(new Error('Please add at least one food photo.'));
      return;
    }

    if (listing.verdict === 'UNSAFE' && !reason.trim()) {
      setError(new Error('Please provide a reason for your decision.'));
      return;
    }

    setBusy(true);
    setError(null);

    try {
      const photoKeys = [...listing.photoKeys];

      for (const photo of photos) {
        const key = await uploadFile(photo, 'PHOTO');
        photoKeys.push(key);
      }

      await services.listings.patchListing(
        listing.listingId,
        { photoKeys },
      );

      const confirmed = await services.listings.confirmListing(
        listing.listingId,
        {
          decision: 'ACCEPT',
          ...(reason.trim() ? { reason: reason.trim() } : {}),
        },
      );

      setListing(confirmed);
      setPhotos([]);
      setPreviews([]);
      navigate('/dashboard', { replace: true });
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  // Loading state
  if (loading) {
    return (
      <main className="speak-list-page">
        <h1>List food</h1>
        <LoadingState count={3} />
      </main>
    );
  }

  // Draft creation error state
  if (!listing) {
    return (
      <main className="speak-list-page">
        <h1>List food</h1>
        <ErrorBanner
          error={error ?? new Error('Could not create a food listing.')}
          onRetry={() => void loadDraft()}
        />
      </main>
    );
  }

  return (
    <main className="speak-list-page">
      <button
        className="speak-list-back"
        onClick={() => navigate('/dashboard')}
      >
        <ArrowLeft size={18} /> Back to dashboard
      </button>

      <header className="speak-list-heading">
        <span className="speak-list-eyebrow">DONATE FOOD</span>
        <h1>Let's share some food.</h1>
        <p>
          Tell us what is left over. We'll help connect it with a nearby shelter.
        </p>
      </header>

      {error !== null && <ErrorBanner error={error} />}

      <div className="speak-list-layout">
        <div className="speak-list-main">
          <Card className="speak-list-card">
            <div className="speak-list-card-title">
              <span className="speak-list-step">1</span>
              <div>
                <h2>Tell us about your food</h2>
                <p>Type naturally in English, Hindi or Hinglish.</p>
              </div>
            </div>

            <textarea
              value={message}
              onChange={(event) => setMessage(event.target.value)}
              placeholder="Example: 100 plates of veg pulao and paneer are left. They were cooked at 8 PM and are still hot..."
              rows={4}
            />

            <div className="speak-list-actions">
              <Button
                onClick={() => void submitText()}
                disabled={!message.trim() || busy}
              >
                <Send size={17} /> Send details
              </Button>

              <Button
                variant="outline"
                onClick={() =>
                  recording ? stopRecording() : void startRecording()
                }
                disabled={busy}
              >
                {recording ? <MicOff size={17} /> : <Mic size={17} />}
                {recording ? 'Stop recording' : 'Speak instead'}
              </Button>
            </div>

            {recording && (
              <p className="speak-list-recording">
                <span /> Recording… Select Stop recording when finished.
              </p>
            )}

            {APP_CONFIG.useMockApi && (
              <p className="speak-list-demo-note">
                Demo mode: sample AI extraction is used. Real transcription
                requires the backend.
              </p>
            )}
          </Card>

          <Card className="speak-list-card">
            <div className="speak-list-card-title">
              <span className="speak-list-step">2</span>
              <div>
                <h2>Add food photos</h2>
                <p>At least one clear photo is required. Up to five photos.</p>
              </div>
            </div>

            <label className="speak-list-upload">
              <Camera size={25} />
              <strong>Choose food photos</strong>
              <span>JPG, PNG or WEBP · Up to 10 MB each</span>
              <input
                type="file"
                accept="image/*"
                multiple
                onChange={(event) => updatePhotos(event.target.files)}
              />
            </label>

            {previews.length > 0 && (
              <div className="speak-list-photo-grid">
                {previews.map((preview, index) => (
                  <div
                    className="speak-list-photo"
                    key={`${preview}-${index}`}
                  >
                    <img
                      src={preview}
                      alt={`Food preview ${index + 1}`}
                    />
                    <button
                      type="button"
                      aria-label="Remove photo"
                      onClick={() => removePhoto(index)}
                    >
                      <Trash2 size={15} />
                    </button>
                  </div>
                ))}
              </div>
            )}

            <p className="speak-list-photo-count">
              {photos.length} of {MAX_PHOTOS} new photos selected
            </p>
          </Card>

          <Card className="speak-list-card">
            <div className="speak-list-card-title">
              <span className="speak-list-step">3</span>
              <div>
                <h2>Review food details</h2>
                <p>Check and correct the information before sharing.</p>
              </div>
            </div>

            {listing.dishes.length === 0 ? (
              <p className="speak-list-empty">
                Submit your food description above to see extracted details here.
              </p>
            ) : (
              <>
                <label className="speak-list-field">
                  Food name
                  <input
                    value={dishName}
                    onChange={(event) => setDishName(event.target.value)}
                  />
                </label>

                <label className="speak-list-field">
                  Number of plates
                  <input
                    type="number"
                    min="1"
                    value={plates}
                    onChange={(event) => setPlates(event.target.value)}
                  />
                </label>

                <label className="speak-list-field">
                  Current food holding condition
                  <select
                    value={holdingState}
                    onChange={(event) =>
                      setHoldingState(event.target.value as HoldingState)
                    }
                  >
                    <option value="HOT">Kept hot</option>
                    <option value="ROOM_TEMP">Room temperature</option>
                    <option value="CHILLED">Refrigerated / chilled</option>
                  </select>
                </label>

                <label className="speak-list-checkbox">
                  <input
                    type="checkbox"
                    checked={cookedAtUnknown}
                    onChange={(event) =>
                      setCookedAtUnknown(event.target.checked)
                    }
                  />
                  I don't know the exact cooking time.
                </label>

                <Button
                  onClick={() => void saveReview()}
                  disabled={busy}
                >
                  Save reviewed details
                </Button>
              </>
            )}
          </Card>
        </div>

        <aside className="speak-list-side">
          <Card className="speak-list-safety">
            <div className="speak-list-safety-icon">
              <ShieldCheck size={25} />
            </div>

            <h2>Food safety check</h2>

            <span
              className={`speak-list-verdict verdict-${listing.verdict.toLowerCase()}`}
            >
              {listing.verdict}
            </span>

            <p>
              This result comes from the configured food-safety service.
              It is guidance for a human decision, not an automatic approval.
            </p>

            {listing.reasons.length > 0 && (
              <ul>
                {listing.reasons.map((item, index) => (
                  <li key={`${item.code}-${index}`}>
                    {item.code.replaceAll('_', ' ').toLowerCase()}
                  </li>
                ))}
              </ul>
            )}

            <p className="speak-list-safe-until">
              <Clock3 size={15} />
              Safe-until estimate:{' '}
              {new Date(listing.safeUntil).toLocaleString('en-IN')}
            </p>

            <p className="speak-list-rule-version">
              Rules version: {listing.rulesVersion}
            </p>
          </Card>

          <Card className="speak-list-confirm">
            <h2>4. Confirm your food share</h2>
            <p>
              Review the details and safety information. You make the final
              decision.
            </p>

            {listing.verdict === 'UNSAFE' && (
              <label className="speak-list-field">
                Reason for accepting despite the warning
                <textarea
                  rows={3}
                  value={reason}
                  onChange={(event) => setReason(event.target.value)}
                  placeholder="Explain why you are proceeding..."
                />
              </label>
            )}

            <Button
              onClick={() => void submitListing()}
              disabled={busy || listing.dishes.length === 0}
            >
              <CheckCircle2 size={18} />
              {busy ? 'Please wait…' : 'I confirm this food share'}
            </Button>

            <p className="speak-list-confirm-note">
              Your listing will be shared with the matching system after
              confirmation.
            </p>
          </Card>
        </aside>
      </div>
    </main>
  );
}
