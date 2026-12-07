"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { type FormEvent, useState } from "react";

import { ErrorNotice } from "@/components/shop";
import { json, request } from "@/lib/api";
import { useAuth } from "@/lib/auth";

function safeDestination(value: string | null) {
  return value && /^(?:\/(?:cart|checkout|wishlist)|\/orders(?:\/\d+)?|\/payments\/\d+\/(?:success|cancel|failure|pending)|\/products(?:\/[\w-]+)?)$/.test(value) ? value : "/";
}

export function AccountForm({ create, next }: { create: boolean; next?: string | string[] }) {
  const destination = safeDestination(typeof next === "string" ? next : null);
  const accountQuery = destination === "/" ? "" : `?next=${encodeURIComponent(destination)}`;
  const router = useRouter();
  const { signIn } = useAuth();
  const [error, setError] = useState<unknown>(null);
  const [pending, setPending] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    setPending(true);
    setError(null);
    const fields = new FormData(event.currentTarget);
    const credentials = {
      username: String(fields.get("username")).trim(),
      password: String(fields.get("password")),
    };
    const email = String(fields.get("email") ?? "").trim();
    try {
      if (create) {
        await request("/auth/register/", json("POST", { ...credentials, ...(email && { email }) }));
      }
      await signIn(credentials);
      router.replace(destination);
    } catch (failure) {
      setError(failure);
    } finally {
      setPending(false);
    }
  }

  return (
    <section className="shell page-content">
      <div className="account-panel">
        <h1>{create ? "Create an account" : "Sign in"}</h1>
        <form className="form-stack" onSubmit={submit}>
          <label>Username<input name="username" autoComplete="username" maxLength={150} required /></label>
          {create && <label>Email <span className="muted">(optional)</span><input type="email" name="email" autoComplete="email" maxLength={254} /></label>}
          <label>Password<input type="password" name="password" maxLength={128}
            autoComplete={create ? "new-password" : "current-password"} required /></label>
          <ErrorNotice error={error} />
          <button className="button" disabled={pending}>{pending ? "Please wait…" : create ? "Create account" : "Sign in"}</button>
        </form>
        {create
          ? <p>Already registered? <Link className="text-link" href={`/login${accountQuery}`}>Sign in</Link></p>
          : <p>New to Forma? <Link className="text-link" href={`/register${accountQuery}`}>Create an account</Link></p>}
      </div>
    </section>
  );
}
