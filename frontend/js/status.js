export const STATUS = {
  confirmed_operating: {
    label: "Confirmed operating",
    css: "badge-ok",
    explain: "Staff confirmed within the last 3 hours that this service is working.",
  },
  not_recently_confirmed: {
    label: "Not recently confirmed",
    css: "badge-warn",
    explain:
      "The office is scheduled to be open, but staff have not confirmed this service recently. It may still be working.",
  },
  unavailable: {
    label: "Temporarily unavailable",
    css: "badge-bad",
    explain: "Staff have reported a problem with this service. Please check before you travel.",
  },
  outage_ended_unconfirmed: {
    label: "Outage ended, not yet confirmed",
    css: "badge-warn",
    explain:
      "A reported problem has ended, but staff have not yet confirmed that the service is working normally.",
  },
  closed: {
    label: "Closed (outside working hours)",
    css: "badge-closed",
    explain: "The office is outside its working hours today, or closed for a holiday.",
  },
};