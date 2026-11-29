import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ShieldCheck } from "lucide-react";
import { useState, type FormEvent } from "react";
import { post } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { PasswordInput } from "./PasswordInput";
import { Dialog, Field, FormError } from "./ui";
import "./roles.css";

interface Setup {
  secret: string;
  otpauth_uri: string;
  qr_svg: string | null;
}

/** After two-factor changes, refresh who-am-I and everything that shows onboarding progress. */
function useRefreshAccount() {
  const qc = useQueryClient();
  return () => {
    for (const k of ["me", "me-onboarding", "me-overview"]) qc.invalidateQueries({ queryKey: [k] });
  };
}

/** Turn on two-factor: scan the QR code (or type the key) in an authenticator app, then enter its code. */
export function TwoFactorDialog({ onClose, onDone }: { onClose: () => void; onDone: () => void }) {
  const refresh = useRefreshAccount();
  const [code, setCode] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [showKey, setShowKey] = useState(false);
  const [password, setPassword] = useState("");
  // Step 1 confirms the password (so a borrowed session can't add someone else's phone); step 2 shows the QR code.
  const setup = useMutation({
    mutationFn: () => post<Setup>("/api/auth/2fa/setup", { password }),
    onSuccess: () => (setPassword(""), setError(null)),
    onError: setError,
  });
  const enable = useMutation({
    mutationFn: () => post("/api/auth/2fa/enable", { code: code.trim() }),
    onSuccess: () => (refresh(), onDone()),
    onError: setError,
  });

  function confirmPassword(e: FormEvent) {
    e.preventDefault();
    if (!password) return setError("Enter your password.");
    setError(null);
    setup.mutate();
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    if (!/^\d{6}$/.test(code.trim())) return setError("Enter the 6-digit code from your authenticator app.");
    setError(null);
    enable.mutate();
  }

  return (
    <Dialog title="Turn on two-factor" onClose={onClose}>
      {!setup.data ? (
        <form onSubmit={confirmPassword} noValidate style={{ display: "grid", gap: 14 }}>
          <p className="detail-p">First, confirm it’s you. Then you’ll scan a QR code with an authenticator app on your phone.</p>
          <Field id="tf-password" label="Your password">
            <PasswordInput
              id="tf-password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </Field>
          <FormError error={error} />
          <div className="form-actions">
            <button type="button" className="btn btn-secondary" onClick={onClose}>
              Cancel
            </button>
            <button className="btn btn-primary" disabled={setup.isPending}>
              {setup.isPending ? "Checking…" : "Continue"}
            </button>
          </div>
        </form>
      ) : (
        <form onSubmit={submit} noValidate style={{ display: "grid", gap: 14 }}>
          <ol className="tf-steps">
            <li>
              Open an authenticator app on your phone, such as Google Authenticator, Microsoft Authenticator or Zoho OneAuth.
            </li>
            <li>
              Add an account and scan this QR code
              {setup.data?.qr_svg ? "" : " (or type the setup key)"}.
            </li>
            <li>Type the 6-digit code the app shows.</li>
          </ol>
          {setup.data?.qr_svg && (
            <div className="tf-qr" role="img" aria-label="QR code to add the Team Hub to your authenticator app">
              <img src={setup.data.qr_svg} alt="" width={180} height={180} />
            </div>
          )}
          {setup.data && (
            <>
              <button
                type="button"
                className="link-btn"
                style={{ justifySelf: "start" }}
                onClick={() => setShowKey(!showKey)}
                aria-expanded={showKey}
              >
                {showKey ? "Hide the setup key" : "Can’t scan? Type a key instead"}
              </button>
              {showKey && (
                <Field id="tf-key" label="Setup key">
                  <input
                    id="tf-key"
                    className="input num"
                    readOnly
                    value={setup.data.secret.replace(/(.{4})/g, "$1 ").trim()}
                    onFocus={(e) => e.target.select()}
                  />
                </Field>
              )}
            </>
          )}
          <Field id="tf-code" label="6-digit code">
            <input
              id="tf-code"
              className="input num"
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={6}
              value={code}
              onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
            />
          </Field>
          <FormError error={error} />
          <div className="form-actions">
            <button type="button" className="btn btn-secondary" onClick={onClose}>
              Cancel
            </button>
            <button className="btn btn-primary" disabled={enable.isPending || !setup.data}>
              {enable.isPending ? "Turning on…" : "Turn on"}
            </button>
          </div>
        </form>
      )}
    </Dialog>
  );
}

/** Turn two-factor off: needs the password and a current code. */
export function TurnOffTwoFactorDialog({ onClose, onDone }: { onClose: () => void; onDone: () => void }) {
  const refresh = useRefreshAccount();
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [error, setError] = useState<unknown>(null);
  const disable = useMutation({
    mutationFn: () => post("/api/auth/2fa/disable", { password, code: code.trim() }),
    onSuccess: () => (refresh(), onDone()),
    onError: setError,
  });

  function submit(e: FormEvent) {
    e.preventDefault();
    if (!password) return setError("Enter your password.");
    if (!/^\d{6}$/.test(code.trim())) return setError("Enter the 6-digit code from your authenticator app.");
    setError(null);
    disable.mutate();
  }

  return (
    <Dialog title="Turn off two-factor" onClose={onClose}>
      <form onSubmit={submit} noValidate style={{ display: "grid", gap: 14 }}>
        <p className="detail-p">Your account will only need your password to sign in. We recommend keeping two-factor on.</p>
        <Field id="tfo-pw" label="Password">
          <PasswordInput
            id="tfo-pw"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoFocus
          />
        </Field>
        <Field id="tfo-code" label="6-digit code">
          <input
            id="tfo-code"
            className="input num"
            inputMode="numeric"
            autoComplete="one-time-code"
            maxLength={6}
            value={code}
            onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
          />
        </Field>
        <FormError error={error} />
        <div className="form-actions">
          <button type="button" className="btn btn-secondary" onClick={onClose}>
            Keep it on
          </button>
          <button className="btn btn-primary" disabled={disable.isPending}>
            {disable.isPending ? "Turning off…" : "Turn off"}
          </button>
        </div>
      </form>
    </Dialog>
  );
}

/** The two-factor row in Settings: status, and a button to turn it on (or off, where allowed). */
export function TwoFactorSetting({ onChanged }: { onChanged?: (text: string) => void }) {
  const { me } = useAuth();
  const [dialog, setDialog] = useState<null | "on" | "off">(null);
  const on = !!me?.totp_enabled;
  const canTurnOff = on && !me?.two_factor_required;
  return (
    <div className="setting">
      <div className="setting-head">
        <span className="setting-title">Two-factor authentication</span>
        <span className={`chip ${on ? "chip-success" : "chip-warning"}`}>{on ? "On" : "Off"}</span>
      </div>
      <p className="field-hint">
        {on
          ? "Signing in needs your password and a code from your authenticator app."
          : "Protect your account with a code from your phone each time you sign in on a new device."}
      </p>
      {!on && (
        <button className="btn btn-primary btn-block" style={{ marginTop: 10 }} onClick={() => setDialog("on")}>
          <ShieldCheck size={16} aria-hidden="true" /> Turn on two-factor
        </button>
      )}
      {canTurnOff && (
        <button className="link-btn" style={{ marginTop: 8 }} onClick={() => setDialog("off")}>
          Turn off two-factor
        </button>
      )}
      {dialog === "on" && (
        <TwoFactorDialog
          onClose={() => setDialog(null)}
          onDone={() => (setDialog(null), onChanged?.("Two-factor authentication is on."))}
        />
      )}
      {dialog === "off" && (
        <TurnOffTwoFactorDialog
          onClose={() => setDialog(null)}
          onDone={() => (setDialog(null), onChanged?.("Two-factor authentication is off."))}
        />
      )}
    </div>
  );
}
