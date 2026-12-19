export function initEnquiryForm() {
  document.querySelectorAll("[data-enquiry-form]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      if (!form.reportValidity()) return;

      const values = new FormData(form);
      const value = (name) => String(values.get(name) || "").trim();
      const subject = `GLab Enterprise enquiry — ${value("enquiryType")}`;
      const body = [
        "GLab Enterprise enquiry",
        "",
        `Name: ${value("name")}`,
        `Email: ${value("email")}`,
        `Organisation: ${value("organisation") || "Not provided"}`,
        `Enquiry type: ${value("enquiryType")}`,
        `Area of interest: ${value("interest") || "Not specified"}`,
        `Expected timeframe: ${value("timeframe") || "Not decided"}`,
        "",
        "Message:",
        value("message"),
        "",
        "Prepared using the GLab Enterprise website contact form."
      ].join("\n");

      const mailto = `mailto:he.3.glab.verse@gmail.com?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
      const status = form.querySelector("[data-enquiry-status]");
      if (status) {
        status.textContent =
          "Your email application should open with the enquiry draft. Review the details and choose Send there. Nothing has been sent by this website.";
      }
      window.location.href = mailto;
    });
  });
}
