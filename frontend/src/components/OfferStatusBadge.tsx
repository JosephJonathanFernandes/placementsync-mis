import type { OfferStatus } from "@/types";

export const OFFER_STATUSES: OfferStatus[] = [
  "offered",
  "accepted",
  "declined",
  "joined",
  "revoked",
];

export const OFFER_STATUS_LABELS: Record<OfferStatus, string> = {
  offered: "Offered",
  accepted: "Accepted",
  declined: "Declined",
  joined: "Joined",
  revoked: "Revoked",
};

const STATUS_CLASSES: Record<OfferStatus, string> = {
  offered: "bg-amber-50 text-amber-700 border-amber-200",
  accepted: "bg-sky-50 text-sky-700 border-sky-200",
  declined: "bg-red-50 text-red-700 border-red-200",
  joined: "bg-emerald-50 text-emerald-700 border-emerald-200",
  revoked: "bg-gray-100 text-gray-600 border-gray-200",
};

export function offerStatusLabel(status: string | null | undefined): string {
  if (status && status in OFFER_STATUS_LABELS) {
    return OFFER_STATUS_LABELS[status as OfferStatus];
  }
  return OFFER_STATUS_LABELS.offered;
}

export function offerStatusClass(status: string | null | undefined): string {
  const key = (status && status in STATUS_CLASSES ? status : "offered") as OfferStatus;
  return STATUS_CLASSES[key];
}

export function OfferStatusBadge({ status }: { status: string | null | undefined }) {
  return (
    <span
      className={`inline-flex rounded-full border px-2 py-0.5 text-xs font-medium ${offerStatusClass(
        status,
      )}`}
    >
      {offerStatusLabel(status)}
    </span>
  );
}
