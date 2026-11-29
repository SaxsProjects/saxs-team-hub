import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Download, ExternalLink, Upload } from "lucide-react";
import { useId, useRef, useState } from "react";
import { api, downloadFile } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { COMPANY_DOMAIN, ZOHO_PROFILE_URL, displayName } from "../lib/roles";
import { Avatar } from "./Avatar";
import { FormError } from "./ui";
import "./roles.css";

const MAX_BYTES = 5 * 1024 * 1024;
const TYPES = ["image/jpeg", "image/png", "image/webp"];

/** Your profile photo: shown across the Team Hub, and downloadable to use the same photo in your mailbox.
 *  Zoho Mail has no way for other apps to set its photo, so the mailbox photo is changed in Zoho itself. */
export function ProfilePhoto({ onChanged, compact = false }: { onChanged?: (text: string) => void; compact?: boolean }) {
  const { me } = useAuth();
  const qc = useQueryClient();
  const input = useRef<HTMLInputElement>(null);
  const inputId = useId();
  const [error, setError] = useState<unknown>(null);
  const isCompanyMail = (me?.email ?? "").toLowerCase().endsWith(COMPANY_DOMAIN);
  const hasPhoto = !!me?.avatar_url;

  const refresh = () => {
    for (const k of ["me", "me-onboarding", "me-overview", "me-profile", "dashboard"]) qc.invalidateQueries({ queryKey: [k] });
  };
  const upload = useMutation({
    mutationFn: (file: File) => {
      const form = new FormData();
      form.append("file", file);
      return api<{ avatar_url: string }>("/api/me/avatar", { method: "PUT", body: form });
    },
    onSuccess: () => (refresh(), onChanged?.("Profile photo saved.")),
    onError: setError,
  });
  const remove = useMutation({
    mutationFn: () => api<void>("/api/me/avatar", { method: "DELETE" }),
    onSuccess: () => (refresh(), onChanged?.("Profile photo removed.")),
    onError: setError,
  });
  const download = useMutation({ mutationFn: () => downloadFile("/api/me/avatar.jpg", "profile-photo.jpg"), onError: setError });

  function pick(file: File | undefined) {
    if (!file) return;
    if (!TYPES.includes(file.type)) return setError("Choose a JPEG, PNG or WebP photo.");
    if (file.size > MAX_BYTES) return setError("The photo is larger than 5 MB. Choose a smaller one.");
    setError(null);
    upload.mutate(file);
  }

  const name = displayName(me);
  return (
    <div className="photo-card">
      <div className="photo-row">
        <Avatar url={me?.avatar_url} name={name} size={compact ? 64 : 80} />
        <div className="photo-text">
          <p className="setting-title">{hasPhoto ? "Your profile photo" : "No photo yet"}</p>
          <p className="field-hint">
            {hasPhoto ? "Your team sees it next to your name in the Team Hub." : "Add a clear photo of your face so the team recognises you."}
          </p>
          <div className="photo-actions">
            <input
              ref={input}
              id={inputId}
              type="file"
              accept={TYPES.join(",")}
              className="sr-only"
              onChange={(e) => (pick(e.target.files?.[0]), (e.target.value = ""))}
            />
            <button className="btn btn-primary" onClick={() => input.current?.click()} disabled={upload.isPending}>
              <Upload size={16} aria-hidden="true" /> {upload.isPending ? "Uploading…" : hasPhoto ? "Change photo" : "Upload photo"}
            </button>
            {hasPhoto && (
              <>
                <button className="btn btn-secondary" onClick={() => download.mutate()} disabled={download.isPending}>
                  <Download size={16} aria-hidden="true" /> Download
                </button>
                <button className="link-btn" onClick={() => remove.mutate()} disabled={remove.isPending}>
                  Remove
                </button>
              </>
            )}
          </div>
          <p className="field-hint">JPEG, PNG or WebP, up to 5 MB. Location data is removed from the photo.</p>
        </div>
      </div>
      <FormError error={error} />
      {!compact && (
        <details className="photo-help">
          <summary>{isCompanyMail ? "Use the same photo in Zoho Mail" : "Use the same photo on your email account"}</summary>
          {isCompanyMail ? (
            <ol className="tf-steps">
              <li>Download your Team Hub photo with the Download button above.</li>
              <li>
                Open your Zoho profile:{" "}
                <a href={ZOHO_PROFILE_URL} target="_blank" rel="noopener noreferrer">
                  accounts.zoho.com <ExternalLink size={12} aria-hidden="true" />
                </a>{" "}
                and sign in with {me?.email}.
              </li>
              <li>Click your picture, choose Change and upload the photo. Zoho Mail shows it from then on.</li>
              <li>Changed your photo in Zoho first? Download it from Zoho and upload it here, so both match.</li>
            </ol>
          ) : (
            <p className="detail-p">
              Download your Team Hub photo with the Download button above, then upload it in your email account’s profile settings (for
              Gmail: myaccount.google.com → Personal info → Photo).
            </p>
          )}
          <p className="field-hint">Zoho Mail doesn’t let other apps change its photo, so this is the one step you do in Zoho itself.</p>
        </details>
      )}
    </div>
  );
}
