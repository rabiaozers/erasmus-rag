/* Application kit for an Erasmus+ traineeship (and internships in general):
   - CV builder: a one-page, single-column CV with a live preview, saved as PDF through the browser's print dialog
   - Templates: the emails and letters of a traineeship application, filled in with the student's details
   - Steps: the application timeline, with IGU's rules and page numbers where the guides state them
   Nothing here is sent to the server: the details stay in this browser (localStorage). */
(function () {
  const L = () => (typeof lang !== "undefined" && lang === "tr" ? "tr" : "en");
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const pick = (o) => (o && typeof o === "object" && "en" in o ? o[L()] : o);
  const store = {
    get(k, d) { try { const v = localStorage.getItem(k); return v === null ? d : JSON.parse(v); } catch (e) { return d; } },
    set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} }
  };
  const resize = () => { if (typeof resizeFrame === "function") resizeFrame(); };

  /* ---------- texts ---------- */
  const T = {
    en: {
      title: "Application kit: CV, emails and steps",
      tabs: { cv: "🧾 CV", templates: "✉️ templates", steps: "✅ steps" },
      privacy: "Your details stay in this browser. Nothing on this screen is sent to the server.",
      cvIntro: "Fill in the form and the preview updates. Keep it to one page, in English, and start every bullet with a verb.",
      sample: "fill with an example", clear: "clear", pdf: "save as PDF", html: "download HTML", add: "+ add", remove: "remove",
      pdfHint: "In the print window choose \"Save as PDF\" and turn off headers and footers.",
      confirmClear: "Clear all CV fields?",
      sections: { personal: "Personal details", summary: "Summary", education: "Education", experience: "Experience",
        projects: "Projects", skills: "Skills", languages: "Languages", certificates: "Certificates" },
      oneLine: "one per line",
      tips: ["One page is enough for a student CV.", "Put the most relevant section first: for a research lab, projects; for a company, experience.",
        "Numbers help: \"cleaned 120k rows\", \"cut report time from 2 days to 2 hours\".", "Add your GitHub link and pin the projects you mention.",
        "Use the same name for the file: Name_Surname_CV.pdf."],
      tplIntro: "Fill in the details once; every template below uses them. Anything still in [brackets] needs your input.",
      detailsTitle: "Details for the templates", copy: "copy", copied: "copied ✓", subject: "Subject", when: "when to use it",
      stepsIntro: "The steps of an Erasmus+ traineeship at IGU, in order. Tick them off as you go; your progress stays in this browser.",
      general: "general Erasmus+ step", fromExperience: "tip from a real application",
      done: "done"
    },
    tr: {
      title: "Başvuru kiti: CV, e-postalar ve adımlar",
      tabs: { cv: "🧾 CV", templates: "✉️ şablonlar", steps: "✅ adımlar" },
      privacy: "Bilgilerin sadece bu tarayıcıda kalır. Bu ekrandaki hiçbir şey sunucuya gönderilmez.",
      cvIntro: "Formu doldur, önizleme kendiliğinden güncellenir. Tek sayfa ve İngilizce olsun; her maddeye bir fiille başla.",
      sample: "örnekle doldur", clear: "temizle", pdf: "PDF olarak kaydet", html: "HTML indir", add: "+ ekle", remove: "sil",
      pdfHint: "Yazdırma penceresinde \"PDF olarak kaydet\"i seç ve üst bilgi/alt bilgiyi kapat.",
      confirmClear: "Tüm CV alanları silinsin mi?",
      sections: { personal: "Kişisel bilgiler", summary: "Özet", education: "Eğitim", experience: "Deneyim",
        projects: "Projeler", skills: "Beceriler", languages: "Diller", certificates: "Sertifikalar" },
      oneLine: "her satıra bir tane",
      tips: ["Öğrenci CV'si için tek sayfa yeterli.", "En ilgili bölümü üste koy: araştırma laboratuvarı için projeler, şirket için deneyim.",
        "Sayılar işe yarar: \"120 bin satırı temizledim\", \"rapor süresini 2 günden 2 saate indirdim\".", "GitHub linkini ekle ve bahsettiğin projeleri sabitle.",
        "Dosya adını düzgün koy: Ad_Soyad_CV.pdf."],
      tplIntro: "Bilgileri bir kez doldur; aşağıdaki bütün şablonlar onları kullanır. Hâlâ [köşeli parantez] içinde kalan yerleri sen doldurmalısın.",
      detailsTitle: "Şablonlar için bilgiler", copy: "kopyala", copied: "kopyalandı ✓", subject: "Konu", when: "ne zaman kullanılır",
      stepsIntro: "İGÜ'de bir Erasmus+ stajının adımları, sırasıyla. Yaptıkça işaretle; ilerlemen bu tarayıcıda kalır.",
      general: "genel Erasmus+ adımı", fromExperience: "gerçek bir başvurudan ipucu",
      done: "tamam"
    }
  };
  const t = (k) => T[L()][k];

  /* ---------- CV ---------- */
  const EMPTY_CV = { name: "", headline: "", email: "", phone: "", city: "", linkedin: "", github: "", summary: "",
    education: [], experience: [], projects: [], skills: "", languages: "", certificates: "" };
  const SAMPLE_CV = {   // a made-up student, so nobody's real data is in the code
    name: "Deniz Yılmaz", headline: "Management Information Systems student · Data & ML",
    email: "deniz.yilmaz@example.com", phone: "+90 5xx xxx xx xx", city: "Istanbul, Türkiye",
    linkedin: "linkedin.com/in/deniz-yilmaz", github: "github.com/deniz-yilmaz",
    summary: "Third-year Management Information Systems student interested in data analysis and machine learning. Looking for an Erasmus+ traineeship where I can work on real data problems with a research or product team.",
    education: [{ school: "Istanbul Gelişim University", degree: "BSc, Management Information Systems", place: "Istanbul, Türkiye", dates: "2023 – 2027 (expected)",
      details: "GPA 3.10/4.00\nRelevant courses: Databases, Statistics, Artificial Intelligence, Web Programming" }],
    experience: [{ role: "Data Analyst Intern", org: "Example Logistics", place: "Istanbul", dates: "Jul 2025 – Aug 2025",
      details: "Cleaned and merged 120k shipment records with pandas\nBuilt a Power BI dashboard used in the weekly operations meeting\nAutomated a monthly Excel report with Python, cutting it from 2 days to 2 hours" }],
    projects: [{ name: "Customer churn prediction", link: "github.com/deniz-yilmaz/churn", dates: "2025",
      details: "Trained and compared logistic regression and gradient boosting models (scikit-learn)\nExplained the main churn drivers to a non-technical audience" },
      { name: "Course Q&A chatbot", link: "github.com/deniz-yilmaz/course-bot", dates: "2026",
      details: "Built a retrieval-augmented chatbot over course documents with page citations\nServed it with FastAPI and Docker" }],
    skills: "Python (pandas, scikit-learn), SQL (PostgreSQL), Power BI, Git, Docker, FastAPI",
    languages: "Turkish (native), English (B2)",
    certificates: "Data Science with Python – training certificate (2024)"
  };
  const LISTS = {
    education: { fields: [["school", "University / school"], ["degree", "Degree and field"], ["place", "City, country"], ["dates", "Dates"]], details: "GPA, relevant courses" },
    experience: { fields: [["role", "Role"], ["org", "Company / institution"], ["place", "City"], ["dates", "Dates"]], details: "What you did and achieved" },
    projects: { fields: [["name", "Project name"], ["link", "Link (GitHub)"], ["dates", "Year"]], details: "What you built, with which tools" }
  };
  const PERSONAL = [["name", "Name Surname"], ["headline", "Headline (e.g. MIS student · Data & ML)"], ["email", "Email"], ["phone", "Phone"],
    ["city", "City, country"], ["linkedin", "LinkedIn"], ["github", "GitHub"]];

  let cv = Object.assign({}, EMPTY_CV, store.get("kitCV", {}));
  const saveCV = () => store.set("kitCV", cv);
  const lines = (s) => String(s || "").split("\n").map((x) => x.trim()).filter(Boolean);

  /* The CV as a standalone HTML document: used for the preview, the PDF and the download. */
  function cvHTML(c) {
    const contact = [c.email, c.phone, c.city, c.linkedin, c.github].filter(Boolean).map(esc).join(" · ");
    const section = (title, body) => (body ? `<h2>${esc(title)}</h2>${body}` : "");
    const entry = (left, sub, right, details) => `<div class="entry"><div class="row"><b>${left}</b><span>${esc(right)}</span></div>
      ${sub ? `<div class="sub">${sub}</div>` : ""}${lines(details).length ? `<ul>${lines(details).map((d) => `<li>${esc(d)}</li>`).join("")}</ul>` : ""}</div>`;
    const S = { summary: "Summary", education: "Education", experience: "Experience", projects: "Projects", skills: "Skills",
      languages: "Languages", certificates: "Certificates" };    // a CV in English keeps English headings
    const edu = c.education.filter((e) => e.school || e.degree).map((e) => entry(esc(e.school), [esc(e.degree), esc(e.place)].filter(Boolean).join(" · "), e.dates, e.details)).join("");
    const exp = c.experience.filter((e) => e.role || e.org).map((e) => entry(esc(e.role), [esc(e.org), esc(e.place)].filter(Boolean).join(" · "), e.dates, e.details)).join("");
    const pro = c.projects.filter((p) => p.name).map((p) => entry(esc(p.name), esc(p.link), p.dates, p.details)).join("");
    const simple = (s) => (s ? `<p>${esc(s)}</p>` : "");
    return `<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>${esc(c.name || "CV")}</title><style>
      @page { size: A4; margin: 14mm 15mm; }
      body { font-family: Arial, Helvetica, sans-serif; color: #1f2430; font-size: 10.5pt; line-height: 1.35; margin: 0; }
      .cv { max-width: 180mm; margin: 0 auto; }
      h1 { font-size: 20pt; margin: 0; letter-spacing: .3px; }
      .headline { font-size: 11pt; color: #444; margin-top: 2px; }
      .contact { font-size: 9.5pt; color: #333; margin-top: 4px; }
      h2 { font-size: 10.5pt; text-transform: uppercase; letter-spacing: 1px; color: #7a2d5a; border-bottom: 1.2px solid #7a2d5a; padding-bottom: 2px; margin: 12px 0 5px; }
      .entry { margin-bottom: 6px; } .row { display: flex; justify-content: space-between; gap: 10px; }
      .row span { white-space: nowrap; color: #444; } .sub { color: #444; font-style: italic; }
      ul { margin: 2px 0 0; padding-left: 16px; } li { margin: 1px 0; } p { margin: 0; }
    </style></head><body><div class="cv">
      <h1>${esc(c.name || "Name Surname")}</h1>${c.headline ? `<div class="headline">${esc(c.headline)}</div>` : ""}
      ${contact ? `<div class="contact">${contact}</div>` : ""}
      ${section(S.summary, simple(c.summary))}${section(S.education, edu)}${section(S.experience, exp)}${section(S.projects, pro)}
      ${section(S.skills, simple(c.skills))}${section(S.languages, simple(c.languages))}${section(S.certificates, lines(c.certificates).length ? `<ul>${lines(c.certificates).map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : "")}
    </div></body></html>`;
  }

  function renderCV(body) {
    const input = (path, label, value, area) => area
      ? `<label class="kf"><span>${esc(label)}</span><textarea data-path="${path}" rows="3">${esc(value)}</textarea></label>`
      : `<label class="kf"><span>${esc(label)}</span><input data-path="${path}" value="${esc(value)}"></label>`;
    const listForm = (key) => {
      const spec = LISTS[key];
      const items = cv[key].map((item, i) => `<div class="card">${spec.fields.map(([f, label]) => input(`${key}.${i}.${f}`, label, item[f])).join("")}
        ${input(`${key}.${i}.details`, `${spec.details} (${t("oneLine")})`, item.details, true)}
        <button type="button" class="btn" data-remove="${key}.${i}">${esc(t("remove"))}</button></div>`).join("");
      return `<h3>${esc(t("sections")[key])}</h3>${items}<button type="button" class="btn" data-add="${key}">${esc(t("add"))}</button>`;
    };
    body.innerHTML = `<p>${esc(t("cvIntro"))}</p>
      <div class="kit-actions"><button type="button" class="btn" id="cv-sample">${esc(t("sample"))}</button>
        <button type="button" class="btn" id="cv-clear">${esc(t("clear"))}</button>
        <button type="button" class="btn main" id="cv-pdf">${esc(t("pdf"))}</button>
        <button type="button" class="btn" id="cv-html">${esc(t("html"))}</button></div>
      <p><small>${esc(t("pdfHint"))}</small></p>
      <div class="kit-grid"><div class="kit-form">
        <h3>${esc(t("sections").personal)}</h3>${PERSONAL.map(([f, label]) => input(f, label, cv[f])).join("")}
        <h3>${esc(t("sections").summary)}</h3>${input("summary", "2–3 sentences", cv.summary, true)}
        ${listForm("education")}${listForm("experience")}${listForm("projects")}
        <h3>${esc(t("sections").skills)}</h3>${input("skills", "Python, SQL, …", cv.skills)}
        <h3>${esc(t("sections").languages)}</h3>${input("languages", "Turkish (native), English (B2)", cv.languages)}
        <h3>${esc(t("sections").certificates)}</h3>${input("certificates", t("oneLine"), cv.certificates, true)}
      </div><div class="kit-preview"><iframe id="cv-preview" title="CV preview"></iframe></div></div>
      <div class="card note"><b>💡</b><ul>${t("tips").map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div>
      <p><small>${esc(t("privacy"))}</small></p>`;

    const preview = body.querySelector("#cv-preview");
    const refresh = () => { preview.srcdoc = cvHTML(cv); };
    refresh();
    body.querySelectorAll("[data-path]").forEach((el) => el.addEventListener("input", () => {
      const parts = el.dataset.path.split(".");
      if (parts.length === 1) cv[parts[0]] = el.value; else cv[parts[0]][Number(parts[1])][parts[2]] = el.value;
      saveCV(); refresh();
    }));
    body.querySelectorAll("[data-add]").forEach((b) => b.onclick = () => {
      const key = b.dataset.add; const item = {}; LISTS[key].fields.forEach(([f]) => { item[f] = ""; }); item.details = "";
      cv[key] = cv[key].concat([item]); saveCV(); renderCV(body); resize();
    });
    body.querySelectorAll("[data-remove]").forEach((b) => b.onclick = () => {
      const [key, i] = b.dataset.remove.split("."); cv[key] = cv[key].filter((_, k) => k !== Number(i)); saveCV(); renderCV(body); resize();
    });
    body.querySelector("#cv-sample").onclick = () => { cv = JSON.parse(JSON.stringify(SAMPLE_CV)); saveCV(); renderCV(body); resize(); };
    body.querySelector("#cv-clear").onclick = () => { if (confirmSafe(t("confirmClear"))) { cv = JSON.parse(JSON.stringify(EMPTY_CV)); saveCV(); renderCV(body); resize(); } };
    body.querySelector("#cv-pdf").onclick = () => printCV();
    body.querySelector("#cv-html").onclick = () => download(`${(cv.name || "CV").replace(/\s+/g, "_")}_CV.html`, cvHTML(cv));
  }

  function confirmSafe(msg) { try { return window.confirm(msg); } catch (e) { return true; } }
  function download(name, text) {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([text], { type: "text/html" })); a.download = name;
    document.body.appendChild(a); a.click(); a.remove();
  }
  function printCV() {
    const w = window.open("", "_blank");
    if (!w) { download(`${(cv.name || "CV").replace(/\s+/g, "_")}_CV.html`, cvHTML(cv)); return; }   // pop-up blocked: download instead
    w.document.open(); w.document.write(cvHTML(cv)); w.document.close();
    w.onload = () => { w.focus(); w.print(); };
    setTimeout(() => { try { w.focus(); w.print(); } catch (e) {} }, 600);
  }

  /* ---------- templates ---------- */
  const DETAILS = [   // [key, label en, label tr, placeholder]
    ["name", "Your name", "Adın soyadın", "Name Surname"], ["email", "Your email", "E-postan", "name@example.com"],
    ["university", "University", "Üniversite", "Istanbul Gelişim University"], ["department", "Department (in English)", "Bölüm (İngilizce)", "Management Information Systems"],
    ["year", "Year", "Sınıf", "third-year"], ["professor", "Professor / contact surname", "Hoca / kişinin soyadı", "Rossi"],
    ["host", "Host university or company", "Gideceğin üniversite / şirket", "University of …"], ["lab", "Lab, group or team", "Laboratuvar / grup / ekip", "… Lab"],
    ["topic", "Their work you are interested in", "İlgilendiğin çalışmaları", "machine learning for …"], ["project", "One of your projects", "Bir projen", "a churn prediction project"],
    ["skills", "Skills you used there", "O projede kullandığın beceriler", "Python, pandas and scikit-learn"], ["start", "Start date", "Başlangıç", "1 July 2026"],
    ["end", "End date", "Bitiş", "31 August 2026"], ["months", "Months", "Ay", "2"], ["deadline", "Your application deadline", "Başvuru son günü", "28 February"],
    ["sentDate", "Date of your first email", "İlk e-postanın tarihi", "3 February"], ["studentNo", "Student number (only for the IGU email)", "Öğrenci no (sadece İGÜ e-postası için)", ""]
  ];
  const TEMPLATES = [
    { id: "cold", title: { en: "1 · First email to a professor or company", tr: "1 · Hocaya / şirkete ilk e-posta" },
      when: { en: "To find a host. IGU expects you to find the placement yourself, in your field. Send it to 5–10 places and change the first paragraph for each one: name a specific project or paper of theirs.",
        tr: "Staj yeri bulmak için. İGÜ staj yerini senin, kendi alanında bulmanı bekliyor. 5–10 yere gönder ve ilk paragrafı her biri için değiştir: onların belirli bir projesinden ya da makalesinden bahset." },
      src: ["igu-internship-2026:6"],
      subject: "Erasmus+ traineeship request – {department} student from {university}",
      body: `Dear Prof. {professor},

My name is {name}, a {year} {department} student at {university} in Istanbul. I have been reading about your group's work on {topic}, and I would like to ask whether you could host me for an Erasmus+ traineeship of {months} months, ideally from {start} to {end}.

In {project}, I worked with {skills}. I would be glad to contribute to a project in your group and to learn from your team.

My stay would be funded by an Erasmus+ grant from my university, so it would not require funding from your group. If you agree, I would only need a short Letter of Acceptance for my application, and I can send a draft to make this easier.

I have attached my CV. Thank you very much for your time.

Best regards,
{name}
{department}, {university}
{email}` },
    { id: "followup", title: { en: "2 · Follow-up after a week", tr: "2 · Bir hafta sonra hatırlatma" },
      when: { en: "If there is no answer after 7–10 days. Reply in the same thread, keep it short, and send it only once.",
        tr: "7–10 gün içinde cevap gelmezse. Aynı e-posta zincirine kısa bir cevap yaz ve sadece bir kez gönder." },
      subject: "Re: Erasmus+ traineeship request – {department} student from {university}",
      body: `Dear Prof. {professor},

I am writing to follow up on my email of {sentDate} about a possible Erasmus+ traineeship in your group. I understand that you are very busy. If a traineeship is not possible this year, a short reply would also help me plan.

Thank you again for your time.

Best regards,
{name}` },
    { id: "acceptReq", title: { en: "3 · Asking for the Letter of Acceptance", tr: "3 · Kabul mektubunu istemek" },
      when: { en: "After they say yes. At IGU an acceptance letter is not required, but uploading it with the application gives +10 points, so ask before the deadline.",
        tr: "Olumlu cevap gelince. İGÜ'de kabul mektubu zorunlu değil ama başvuruya eklersen +10 puan alırsın; o yüzden son günden önce iste." },
      src: ["igu-internship-2026:6"],
      subject: "Letter of Acceptance for my Erasmus+ traineeship",
      body: `Dear Prof. {professor},

Thank you very much for agreeing to host me. For my Erasmus+ application, I need a Letter of Acceptance from {host}. Ideally it would be on the institution's letterhead, signed and stamped, and state:

- my name and home university,
- the traineeship period ({start} – {end}),
- the department or team and my supervisor,
- a short description of the work ({topic}).

I have attached a draft that you are welcome to edit. My application deadline is {deadline}.

Thank you again for your help.

Best regards,
{name}` },
    { id: "acceptDraft", title: { en: "4 · Draft Letter of Acceptance (for the host)", tr: "4 · Kabul mektubu taslağı (karşı kurum için)" },
      when: { en: "Attach it to the email above. The host puts it on their letterhead, edits it and signs it. Check that the dates match the rest of your file.",
        tr: "Yukarıdaki e-postaya ekle. Karşı kurum kendi antetli kâğıdına koyar, düzenler ve imzalar. Tarihlerin dosyandaki diğer belgelerle aynı olduğunu kontrol et." },
      subject: "",
      body: `LETTER OF ACCEPTANCE

To whom it may concern,

This is to confirm that {name}, a student of {department} at {university} (Türkiye), has been accepted for an Erasmus+ traineeship at {lab}, {host}, from {start} to {end}.

During the traineeship, {name} will work on {topic} under the supervision of Prof. {professor}.

[Place], [Date]

Prof. {professor}
{lab}, {host}
[Signature and stamp]` },
    { id: "motivation", title: { en: "5 · Motivation letter", tr: "5 · Niyet (motivasyon) mektubu" },
      when: { en: "When the host or a program asks for one. Four short paragraphs: why them, what you bring, what you want to learn, closing. Keep it under one page.",
        tr: "Karşı kurum ya da bir program isterse. Dört kısa paragraf: neden onlar, ne getiriyorsun, ne öğrenmek istiyorsun, kapanış. Bir sayfayı geçmesin." },
      subject: "",
      body: `Dear Prof. {professor},

I am applying for an Erasmus+ traineeship at {lab}, {host}. I am a {year} {department} student at {university}, and your work on {topic} is the reason I am writing to you: [one sentence about a specific project or paper of theirs and why it interests you].

In {project}, I used {skills}. [One or two sentences about what you built and one result, with a number if possible.]

During the traineeship I would like to [what you want to learn or do]. This fits my studies because [link to your courses or career plan], and I want to bring this experience back to my final year.

Thank you for considering my application. I would be glad to talk about how I could contribute.

Sincerely,
{name}` },
    { id: "signatures", title: { en: "6 · Asking the host to sign documents", tr: "6 · Karşı kuruma belge imzalatmak" },
      when: { en: "Before and during the mobility: Learning Agreement, Certificate of Arrival, and at the end the traineeship certificate. Some home universities accept only a handwritten signature and the institution's stamp, so say so in advance.",
        tr: "Hareketlilik öncesi ve sırasında: Learning Agreement, varış belgesi ve sonunda staj belgesi. Bazı üniversiteler sadece ıslak imza ve kurum mührü kabul ediyor; bunu baştan belirt." },
      general: true, experience: true,
      subject: "Erasmus+ documents to sign",
      body: `Dear Prof. {professor},

For my Erasmus+ file, I need the following document signed by the host institution: [Learning Agreement for Traineeships / Certificate of Arrival / Traineeship Certificate]. I have attached it with my part already filled in.

My home university requires a handwritten signature and the institution's stamp, so a scanned copy of the signed page would be perfect.

Thank you very much, and sorry for the paperwork.

Best regards,
{name}` },
    { id: "officeTR", title: { en: "7 · Email to IGU's Erasmus office (Turkish)", tr: "7 · İGÜ Erasmus ofisine e-posta (Türkçe)" },
      when: { en: "When you are not sure which document goes where. The Erasmus office is the single point of contact and forwards questions to the faculty when needed.",
        tr: "Hangi belgenin nereye gideceğinden emin olmadığında. Erasmus ofisi tek muhatabın; gerekirse soruyu fakülteye kendisi yönlendirir." },
      experience: true,
      subject: "Erasmus+ Staj Hareketliliği – Belgeler Hk. ({name}, Öğr. No: {studentNo})",
      body: `Merhaba,

Ben {department} bölümü öğrencisi {name} (Öğrenci No: {studentNo}). Erasmus+ staj hareketliliği kapsamında {host} kurumunda {start} – {end} tarihleri arasında staj yapacağım.

Bu süreçte öğrenmek istediklerim:
- Hangi belgeleri iletmem gerektiği,
- Belgeleri hangi formatta (e-posta eki mi, ıslak imzalı asıl mı) ve nereye iletmem gerektiği,
- Stajım zorunlu staj olarak sayılacaksa, staj kaydının nasıl yapılacağı.

Yardımınız için şimdiden teşekkür ederim.

İyi çalışmalar,
{name}
{department}
Öğrenci No: {studentNo}` },
    { id: "thanks", title: { en: "8 · Thank you and reference request (at the end)", tr: "8 · Teşekkür ve referans isteği (staj sonunda)" },
      when: { en: "In your last week. A short thank-you keeps the door open, and asking now for a reference is easier than months later.",
        tr: "Son haftanda. Kısa bir teşekkür kapıyı açık tutar; referansı şimdi istemek aylar sonra istemekten kolaydır." },
      subject: "Thank you",
      body: `Dear Prof. {professor},

As my traineeship comes to an end, I want to thank you for hosting me and for your guidance. Working on {topic} taught me [one concrete thing you learned].

I am now applying for [internships / jobs / master's programmes]. Would you be willing to act as a reference, or to write a short reference letter? I can send you a summary of what I worked on to make it easier.

Thank you again for everything.

Best regards,
{name}` }
  ];
  let details = Object.assign({ university: "Istanbul Gelişim University" }, store.get("kitDetails", {}));

  function fill(text) {
    return text.replace(/\{(\w+)\}/g, (m, key) => {
      const v = (details[key] || "").trim();
      if (v) return v;
      const d = DETAILS.find(([k]) => k === key);
      return `[${d ? d[1] : key}]`;
    });
  }

  function renderTemplates(body) {
    const fields = DETAILS.map(([k, en, tr, ph]) => `<label class="kf"><span>${esc(L() === "tr" ? tr : en)}</span><input data-detail="${k}" value="${esc(details[k] || "")}" placeholder="${esc(ph)}"></label>`).join("");
    const cards = TEMPLATES.map((tp) => {
      const chips = (tp.src || []).map(srcChip).join("") + (tp.general ? `<span class="src">${esc(t("general"))}</span>` : "") +
        (tp.experience ? `<span class="src">${esc(t("fromExperience"))}</span>` : "");
      return `<details class="card tpl" data-tpl="${tp.id}"><summary><b>${esc(pick(tp.title))}</b></summary>
        <p><small><b>${esc(t("when"))}:</b> ${esc(pick(tp.when))}</small><br>${chips}</p>
        ${tp.subject ? `<div class="tpl-subject"><b>${esc(t("subject"))}:</b> <span></span></div>` : ""}
        <pre class="tpl-body"></pre><button type="button" class="btn main" data-copy="${tp.id}">${esc(t("copy"))}</button></details>`;
    }).join("");
    body.innerHTML = `<p>${esc(t("tplIntro"))}</p>
      <details class="card" open><summary><b>${esc(t("detailsTitle"))}</b></summary><div class="kit-fields">${fields}</div></details>
      ${cards}<p><small>${esc(t("privacy"))}</small></p>`;
    const update = () => body.querySelectorAll("[data-tpl]").forEach((el) => {
      const tp = TEMPLATES.find((x) => x.id === el.dataset.tpl);
      const subj = el.querySelector(".tpl-subject span"); if (subj) subj.textContent = fill(tp.subject);
      el.querySelector(".tpl-body").textContent = fill(tp.body);
    });
    update();
    body.querySelectorAll("[data-detail]").forEach((el) => el.addEventListener("input", () => {
      details[el.dataset.detail] = el.value; store.set("kitDetails", details); update();
    }));
    body.querySelectorAll("details").forEach((d) => d.addEventListener("toggle", resize));
    body.querySelectorAll("[data-copy]").forEach((b) => b.onclick = async () => {
      const tp = TEMPLATES.find((x) => x.id === b.dataset.copy);
      const text = (tp.subject ? `${t("subject")}: ${fill(tp.subject)}\n\n` : "") + fill(tp.body);
      try { await navigator.clipboard.writeText(text); }
      catch (e) {                                     // older browsers / blocked clipboard: select the text instead
        const r = document.createRange(); r.selectNodeContents(b.previousElementSibling);
        const s = window.getSelection(); s.removeAllRanges(); s.addRange(r); try { document.execCommand("copy"); } catch (e2) {}
      }
      b.textContent = t("copied"); setTimeout(() => { b.textContent = t("copy"); }, 1500);
    });
  }

  /* ---------- steps ---------- */
  const SRC_LABEL = {
    en: { "igu-internship-2026": "IGU traineeship guide 2026", "igu-study-2026": "IGU study guide 2026" },
    tr: { "igu-internship-2026": "İGÜ staj kılavuzu 2026", "igu-study-2026": "İGÜ öğrenim kılavuzu 2026" }
  };
  const srcChip = (s) => { const [k, p] = s.split(":"); return `<span class="src">${esc(SRC_LABEL[L()][k])} · ${L() === "tr" ? "s." : "p."}${p}</span>`; };
  const STEPS = [
    { en: "Check that you can apply: bachelor's students need a GPA of at least 2.20/4.00.", tr: "Başvurabildiğini kontrol et: lisans öğrencileri için not ortalaması en az 2,20/4,00.", src: ["igu-internship-2026:5"] },
    { en: "Prepare your CV (the CV tab) and a short list of labs or companies in your field.", tr: "CV'ni (CV sekmesi) ve alanındaki laboratuvar ya da şirketlerin kısa bir listesini hazırla." },
    { en: "Find the placement yourself: it must be related to your field of study. Send first emails, follow up once after a week.", tr: "Staj yerini kendin bul: bölümünle ilgili olmalı. İlk e-postaları gönder, bir hafta sonra bir kez hatırlat.", src: ["igu-internship-2026:6"] },
    { en: "Get a Letter of Acceptance before applying: it is not required, but it gives +10 points.", tr: "Başvurudan önce kabul mektubunu al: zorunlu değil ama +10 puan getirir.", src: ["igu-internship-2026:6"] },
    { en: "Compulsory internship? Get written approval from your Departmental Erasmus Coordinator and attach it to the application. The type cannot be changed later.", tr: "Zorunlu staj mı? Bölüm Erasmus koordinatöründen yazılı onay al ve başvuruya ekle. Staj türü sonradan değiştirilemez.", src: ["igu-internship-2026:6"] },
    { en: "Apply on the TURNA portal with your e-Devlet password between 8 and 28 February 2026; upload all documents and your transcript as PDF.", tr: "8–28 Şubat 2026 arasında e-Devlet şifrenle TURNA portalından başvur; tüm belgeleri ve transkriptini PDF olarak yükle.", src: ["igu-internship-2026:11"] },
    { en: "Take the language exam on 11 March 2026, or upload a YDS/YÖKDİL result of 60+ (see the exam screen).", tr: "11 Mart 2026'daki dil sınavına gir ya da 60+ YDS/YÖKDİL sonucunu yükle (sınav ekranına bak).", src: ["igu-internship-2026:3"] },
    { en: "After selection: sign the Learning Agreement for Traineeships with IGU and the host (three signatures).", tr: "Seçildikten sonra: Learning Agreement for Traineeships'i İGÜ ve karşı kurumla imzala (üç imza).", general: true },
    { en: "Before you leave: grant agreement, the online language assessment (OLS), insurance, and a visa if your destination needs one.", tr: "Gitmeden önce: hibe sözleşmesi, çevrimiçi dil değerlendirmesi (OLS), sigorta ve gerekiyorsa vize.", general: true },
    { en: "On arrival: have the Certificate of Arrival signed and stamped by the host.", tr: "Varınca: varış belgesini karşı kuruma imzalatıp mühürlet.", general: true, experience: true },
    { en: "At the end: traineeship certificate and the Learning Agreement after the mobility signed by the host, then the EU participant report by email.", tr: "Sonunda: staj belgesi ve hareketlilik sonrası Learning Agreement'ı karşı kuruma imzalat; ardından e-postayla gelen AB katılımcı raporunu doldur.", general: true },
    { en: "Compulsory internship: ask the Erasmus office how to register it; internships abroad may not be accepted through the online system.", tr: "Zorunlu staj: kaydın nasıl yapılacağını Erasmus ofisine sor; yurtdışı stajlar online sistemden kabul edilmeyebiliyor.", experience: true }
  ];

  function renderSteps(body) {
    const done = store.get("kitSteps", {});
    const n = STEPS.filter((_, i) => done[i]).length;
    body.innerHTML = `<p>${esc(t("stepsIntro"))}</p>
      <div class="meta"><span>${n} / ${STEPS.length} ${esc(t("done"))}</span></div>
      <div class="bar"><span style="width:${Math.round(100 * n / STEPS.length)}%"></span></div>
      ${STEPS.map((s, i) => `<label class="topic card"><input type="checkbox" data-step="${i}" ${done[i] ? "checked" : ""}>
        <span><b>${i + 1}.</b> ${esc(s[L()])}<br>${(s.src || []).map(srcChip).join("")}${s.general ? `<span class="src">${esc(t("general"))}</span>` : ""}${s.experience ? `<span class="src">${esc(t("fromExperience"))}</span>` : ""}</span></label>`).join("")}`;
    body.querySelectorAll("[data-step]").forEach((cb) => cb.onchange = () => {
      const d = store.get("kitSteps", {}); d[cb.dataset.step] = cb.checked; store.set("kitSteps", d); renderSteps(body); resize();
    });
  }

  /* ---------- screen ---------- */
  let root = null, tab = "cv";
  function render() {
    const tabs = Object.entries(t("tabs")).map(([k, v]) => `<button type="button" data-tab="${k}" aria-selected="${tab === k}">${v}</button>`).join("");
    const icon = typeof sprite === "function" ? sprite("suitcase", 2) : "";
    root.innerHTML = `<h2>${icon}${esc(t("title"))}</h2><div class="tabs" role="tablist">${tabs}</div><div id="kit-body"></div>`;
    root.querySelectorAll("[data-tab]").forEach((b) => b.onclick = () => { tab = b.dataset.tab; render(); });
    ({ cv: renderCV, templates: renderTemplates, steps: renderSteps })[tab](root.querySelector("#kit-body"));
    resize();
  }

  window.ApplicationKit = {
    open(el) { root = el; render(); },
    data: { TEMPLATES, DETAILS, STEPS, SAMPLE_CV, cvHTML, fill: (text, d) => { const keep = details; details = d || {}; const r = fill(text); details = keep; return r; } }   // used by tests/test_kit.js
  };
})();
