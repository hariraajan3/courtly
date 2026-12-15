function todayISO(now) {
  now = now || new Date();
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" }).format(now);
}

function slotLabel(hour) {
  // 6 -> "6 AM", 12 -> "12 PM", 18 -> "6 PM"
  const suffix = hour < 12 ? "AM" : "PM";
  const h = hour % 12 === 0 ? 12 : hour % 12;
  return h + " " + suffix;
}

function formatRupees(amount) {
  
  return "₹" + Number(amount).toLocaleString("en-IN");
}

function buildQuoteUrl(courtId, playDate, startHour, hours) {
  const params = new URLSearchParams({
    court_id: courtId, date: playDate, start_hour: startHour, hours: hours
  });
  return "/api/quote?" + params.toString();
}

function buildSelectedQuoteUrl(courtId, playDate, selectedHours) {
  const params = new URLSearchParams({
    court_id: courtId,
    date: playDate,
    selected_hours: selectedHours.join(","),
  });
  return "/api/quote?" + params.toString();
}

function quoteSummary(quote) {
  const label = quote.lines.length === 1 ? "1 hour" : quote.lines.length + " hours";
  return label + ": " + formatRupees(quote.subtotal) + " + GST " + formatRupees(quote.gst) +
    " = " + formatRupees(quote.total);
}

if (typeof module !== "undefined") {
  module.exports = {
    todayISO,
    slotLabel,
    formatRupees,
    buildQuoteUrl,
    buildSelectedQuoteUrl,
    quoteSummary,
  };
}
