/* ==========================================================================
   ApplyFlow AI — Reactive Frontend Application Engine
   ========================================================================== */

class ApplyFlowApp {
    constructor() {
        this.currentTab = "overview";
        this.profile = null;
        this.jobs = [];
        this.emails = [];
        this.settings = null;
        this.currentEditingJobId = null;
        this.ws = null;
        this.wsReconnectTimer = null;

        this.init();
    }

    async init() {
        this.bindEvents();
        this.initWebSocket();
        await this.loadAllData();
    }

    // ----------------------------------------------------
    // WebSocket Real-Time Connection
    // ----------------------------------------------------
    initWebSocket() {
        const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
        const wsUrl = `${protocol}//${window.location.host}/ws/live`;

        try {
            this.ws = new WebSocket(wsUrl);

            this.ws.onopen = () => {
                this.updateWsIndicator(true);
                this.logTerminal("info", "[WEBSOCKET] Connected to ApplyFlow Agent Core.");
            };

            this.ws.onmessage = (event) => {
                try {
                    const data = JSON.parse(event.data);
                    this.handleWsEvent(data);
                } catch (e) {
                    console.error("Error parsing WS message:", e);
                }
            };

            this.ws.onclose = () => {
                this.updateWsIndicator(false);
                this.logTerminal("warn", "[WEBSOCKET] Disconnected. Reconnecting in 3s...");
                clearTimeout(this.wsReconnectTimer);
                this.wsReconnectTimer = setTimeout(() => this.initWebSocket(), 3000);
            };

            this.ws.onerror = (err) => {
                this.updateWsIndicator(false);
            };
        } catch (e) {
            console.error("WebSocket init error:", e);
        }
    }

    updateWsIndicator(connected) {
        const ind = document.getElementById("ws-indicator");
        if (!ind) return;
        if (connected) {
            ind.innerHTML = '<span class="ws-dot"></span> Live';
            ind.style.borderColor = "rgba(16, 185, 129, 0.3)";
            ind.style.color = "#34d399";
        } else {
            ind.innerHTML = '<span class="ws-dot" style="background:#f43f5e;box-shadow:0 0 6px #f43f5e"></span> Offline';
            ind.style.borderColor = "rgba(244, 63, 94, 0.3)";
            ind.style.color = "#fb7185";
        }
    }

    handleWsEvent(event) {
        const type = event.type;
        const msg = event.message || "";

        // Update Agent Status Pill
        const statusText = document.getElementById("agent-status-text");

        if (type === "AGENT_STEP") {
            const step = event.step || "STEP";
            const company = event.company || "Target";
            this.logTerminal("action", `[AGENT ${step}] (${company}): ${msg}`);
            if (statusText) statusText.innerText = `Agent Active: ${company}`;

            if (event.screenshot_path) {
                this.addScreenshotToGallery(company, event.screenshot_path);
            }
        } else if (type === "PIPELINE_COMPLETE") {
            this.logTerminal("success", `[PIPELINE COMPLETE] ${msg}`);
            this.showToast(msg, "success");
            if (statusText) statusText.innerText = "Agent Core: Ready";
            this.loadAllData();
        } else if (type === "EMAIL_RECEIVED" || type === "EMAIL_SYNC_COMPLETE") {
            this.logTerminal("info", `[EMAIL SYNC] ${msg}`);
            this.showToast(msg, "success");
            this.loadAllData();
        } else if (type === "BATCH_START" || type === "BATCH_COMPLETE") {
            this.logTerminal("action", `[BATCH AGENT] ${msg}`);
            this.showToast(msg, "success");
            this.loadAllData();
        }
    }

    logTerminal(level, text) {
        const term = document.getElementById("terminal-stream");
        if (!term) return;

        const line = document.createElement("div");
        line.className = `term-line ${level}`;
        const time = new Date().toLocaleTimeString();
        line.innerText = `[${time}] ${text}`;
        term.appendChild(line);
        term.scrollTop = term.scrollHeight;
    }

    clearTerminalLogs() {
        const term = document.getElementById("terminal-stream");
        if (term) {
            term.innerHTML = '<div class="term-line info">[SYSTEM] Terminal logs cleared. Live streaming active.</div>';
        }
    }

    // ----------------------------------------------------
    // Event Listeners & Navigation
    // ----------------------------------------------------
    bindEvents() {
        // Tab switching
        document.querySelectorAll(".nav-item").forEach(btn => {
            btn.addEventListener("click", () => {
                const tab = btn.dataset.tab;
                this.switchTab(tab);
            });
        });

        // Top bar buttons
        document.getElementById("btn-quick-sync-emails")?.addEventListener("click", () => this.syncEmails());
        document.getElementById("btn-sync-emails-now")?.addEventListener("click", () => this.syncEmails());
        document.getElementById("btn-trigger-batch")?.addEventListener("click", () => this.triggerBatchApply());

        // Scout Job URL Import
        document.getElementById("btn-import-url")?.addEventListener("click", () => this.importJobUrl());
        document.getElementById("input-import-url")?.addEventListener("keypress", (e) => {
            if (e.key === "Enter") this.importJobUrl();
        });

        // Live Job Search Discovery
        document.getElementById("btn-live-search")?.addEventListener("click", () => this.searchLiveJobs());
        document.getElementById("input-live-query")?.addEventListener("keypress", (e) => {
            if (e.key === "Enter") this.searchLiveJobs();
        });

        // Resume Upload & Onboarding Drop Zone
        const dropZone = document.getElementById("resume-drop-zone");
        const fileInput = document.getElementById("input-resume-file");
        if (dropZone && fileInput) {
            dropZone.addEventListener("click", () => fileInput.click());
            fileInput.addEventListener("change", (e) => {
                if (e.target.files && e.target.files[0]) {
                    this.uploadMasterResume(e.target.files[0]);
                }
            });

            dropZone.addEventListener("dragover", (e) => {
                e.preventDefault();
                dropZone.classList.add("dragover");
            });
            dropZone.addEventListener("dragleave", () => dropZone.classList.remove("dragover"));
            dropZone.addEventListener("drop", (e) => {
                e.preventDefault();
                dropZone.classList.remove("dragover");
                if (e.dataTransfer.files && e.dataTransfer.files[0]) {
                    this.uploadMasterResume(e.dataTransfer.files[0]);
                }
            });
        }

        // Remote Job Campaign Trigger
        document.getElementById("btn-start-remote-campaign")?.addEventListener("click", () => this.startRemoteJobCampaign());

        // HITL Studio Modal Actions
        document.getElementById("btn-hitl-save-draft")?.addEventListener("click", () => this.saveHitlDraft());
        document.getElementById("btn-hitl-approve-apply")?.addEventListener("click", () => this.approveAndApplyHitl());
        document.getElementById("btn-download-tailored-pdf")?.addEventListener("click", () => this.downloadTailoredPdf());
    }

    switchTab(tabId) {
        this.currentTab = tabId;
        document.querySelectorAll(".nav-item").forEach(b => {
            b.classList.toggle("active", b.dataset.tab === tabId);
        });
        document.querySelectorAll(".tab-pane").forEach(p => {
            p.classList.toggle("active", p.id === `tab-${tabId}`);
        });

        const titles = {
            overview: ["Command Center", "Real-time autonomous job applications and response tracking"],
            linkedin: ["LinkedIn Direct Copilot", "Direct LinkedIn account connection, 100% remote job scout & Easy Apply automation"],
            scout: ["Job Scout & Match Engine", "Discover, parse, and analyze opportunities with AI match scoring"],
            kanban: ["Application Pipeline", "Track and manage applications across all hiring stages"],
            terminal: ["Live Agent Console", "Real-time Playwright automation execution stream & screenshots"],
            emails: ["Recruiter Email Sync", "Automated inbox monitor with AI intent & status classification"],
            profile: ["Candidate Profile & Knowledge Base", "Master experience, resume highlights, and pre-answered screening bank"],
            settings: ["System Settings", "Autonomous mode guardrails, anti-bot delays, and IMAP credentials"]
        };

        const [title, sub] = titles[tabId] || ["Command Center", ""];
        document.getElementById("page-title").innerText = title;
        document.getElementById("page-subtitle").innerText = sub;
    }

    // ----------------------------------------------------
    // Data Loading & API Calls
    // ----------------------------------------------------
    async loadAllData() {
        await Promise.all([
            this.loadStats(),
            this.loadProfile(),
            this.loadJobs(),
            this.loadEmails(),
            this.loadSettings()
        ]);
    }

    async loadStats() {
        try {
            const res = await fetch("/api/dashboard/stats");
            const data = await res.json();

            document.getElementById("stat-total-jobs").innerText = data.total_jobs;
            document.getElementById("stat-total-applied").innerText = data.total_submitted;
            document.getElementById("stat-interviews").innerText = data.active_interviews + data.offers_count;
            document.getElementById("stat-response-rate").innerText = `${data.response_rate}%`;

            this.renderOverviewStages(data.stage_counts, data.total_jobs);
        } catch (e) {
            console.error("Error loading stats:", e);
        }
    }

    renderOverviewStages(counts, total) {
        const container = document.getElementById("overview-stage-bars");
        if (!container) return;

        const stages = [
            { key: "WISHLIST", label: "Wishlist / Saved", color: "#64748b" },
            { key: "REVIEW_QUEUE", label: "Ready in Review Queue", color: "#a855f7" },
            { key: "APPLIED", label: "Applied via Agent", color: "#6366f1" },
            { key: "ASSESSMENT", label: "Technical Assessments", color: "#f59e0b" },
            { key: "INTERVIEW", label: "Active Interviews", color: "#10b981" },
            { key: "OFFER", label: "Offers Received", color: "#facc15" },
        ];

        let html = "";
        stages.forEach(st => {
            const count = counts[st.key] || 0;
            const pct = total > 0 ? Math.round((count / total) * 100) : 0;
            html += `
                <div class="stage-row">
                    <div class="stage-label-flex">
                        <span>${st.label}</span>
                        <strong>${count} (${pct}%)</strong>
                    </div>
                    <div class="stage-bar-bg">
                        <div class="stage-bar-fill" style="width: ${Math.max(5, pct)}%; background: ${st.color}"></div>
                    </div>
                </div>
            `;
        });
        container.innerHTML = html;
    }

    async loadProfile() {
        try {
            const res = await fetch("/api/profile");
            this.profile = await res.json();

            // Populate sidebar
            const initials = this.profile.full_name.split(" ").map(n => n[0]).join("").toUpperCase();
            document.getElementById("sidebar-user-initials").innerText = initials || "AM";
            document.getElementById("sidebar-user-name").innerText = this.profile.full_name;
            document.getElementById("sidebar-user-role").innerText = this.profile.headline.split("|")[0];

            // Populate Profile form
            document.getElementById("prof-fullname").value = this.profile.full_name || "";
            document.getElementById("prof-headline").value = this.profile.headline || "";
            document.getElementById("prof-email").value = this.profile.email || "";
            document.getElementById("prof-phone").value = this.profile.phone || "";
            document.getElementById("prof-location").value = this.profile.location || "";
            document.getElementById("prof-linkedin").value = this.profile.linkedin_url || "";
            document.getElementById("prof-github").value = this.profile.github_url || "";
            document.getElementById("prof-portfolio").value = this.profile.portfolio_url || "";
            document.getElementById("prof-summary").value = this.profile.summary || "";
            document.getElementById("prof-skills").value = (this.profile.skills || []).join(", ");
            document.getElementById("prof-work-auth").value = this.profile.work_authorization || "";
            document.getElementById("prof-salary").value = this.profile.salary_expectation || "";
            document.getElementById("prof-notice").value = this.profile.notice_period || "";

            const qa = this.profile.qa_bank || {};
            document.getElementById("prof-qa-why").value = qa.why_role || "";
            document.getElementById("prof-qa-achievement").value = qa.greatest_achievement || "";
        } catch (e) {
            console.error("Error loading profile:", e);
        }
    }

    async saveProfile() {
        const skills = document.getElementById("prof-skills").value.split(",").map(s => s.trim()).filter(Boolean);
        const qa_bank = {
            ...this.profile.qa_bank,
            why_role: document.getElementById("prof-qa-why").value,
            greatest_achievement: document.getElementById("prof-qa-achievement").value,
        };

        const payload = {
            full_name: document.getElementById("prof-fullname").value,
            headline: document.getElementById("prof-headline").value,
            email: document.getElementById("prof-email").value,
            phone: document.getElementById("prof-phone").value,
            location: document.getElementById("prof-location").value,
            linkedin_url: document.getElementById("prof-linkedin").value,
            github_url: document.getElementById("prof-github").value,
            portfolio_url: document.getElementById("prof-portfolio").value,
            summary: document.getElementById("prof-summary").value,
            skills: skills,
            work_authorization: document.getElementById("prof-work-auth").value,
            salary_expectation: document.getElementById("prof-salary").value,
            notice_period: document.getElementById("prof-notice").value,
            qa_bank: qa_bank,
        };

        try {
            const res = await fetch("/api/profile", {
                method: "PUT",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });
            this.profile = await res.json();
            this.showToast("Candidate profile and knowledge base updated!", "success");
            this.loadProfile();
        } catch (e) {
            this.showToast("Failed to save profile.", "error");
        }
    }

    async loadJobs() {
        try {
            const res = await fetch("/api/jobs");
            this.jobs = await res.json();

            // Update badge counts
            document.getElementById("scout-jobs-count").innerText = `${this.jobs.length} Positions`;
            document.getElementById("kanban-badge-count").innerText = this.jobs.length;
            document.getElementById("kanban-summary-text").innerText = `Showing all ${this.jobs.length} tracked applications`;

            this.renderScoutJobsGrid();
            this.renderKanbanBoard();
        } catch (e) {
            console.error("Error loading jobs:", e);
        }
    }

    renderScoutJobsGrid() {
        const grid = document.getElementById("scout-jobs-grid");
        if (!grid) return;

        let html = "";
        this.jobs.forEach(job => {
            const app = job.application || {};
            const status = app.status || "WISHLIST";
            const skills = (job.required_skills || []).slice(0, 5);

            html += `
                <div class="job-card">
                    <div>
                        <div class="job-card-top">
                            <div class="job-title-wrap">
                                <h4>${job.title}</h4>
                                <div class="job-company">${job.company}</div>
                            </div>
                            <span class="badge ${job.match_score >= 90 ? 'badge-emerald' : 'badge-cyan'}">${job.match_score}% Match</span>
                        </div>
                        <div class="job-meta-row">
                            <span><i class="fa-solid fa-location-dot"></i> ${job.location}</span>
                            <span><i class="fa-solid fa-layer-group"></i> ${job.platform}</span>
                            <span><i class="fa-solid fa-money-bill-wave"></i> ${job.salary}</span>
                        </div>
                        <div class="job-skills-tags">
                            ${skills.map(s => `<span class="skill-tag">${s}</span>`).join("")}
                        </div>
                    </div>
                    <div class="job-card-footer">
                        <span class="badge badge-purple">${status.replace("_", " ")}</span>
                        <div style="display:flex;gap:6px;">
                            <button class="btn btn-sm btn-outline" onclick="app.openHitlModal(${job.id})">
                                <i class="fa-solid fa-pen-to-square"></i> Review
                            </button>
                            <button class="btn btn-sm btn-primary" onclick="app.triggerApplySingle(${job.id})">
                                <i class="fa-solid fa-bolt"></i> Apply
                            </button>
                        </div>
                    </div>
                </div>
            `;
        });
        grid.innerHTML = html;
    }

    renderKanbanBoard() {
        const stages = ["WISHLIST", "REVIEW_QUEUE", "APPLYING", "APPLIED", "ASSESSMENT", "INTERVIEW", "OFFER"];
        
        // Reset columns
        stages.forEach(stage => {
            const col = document.getElementById(`col-${stage}`);
            const countEl = document.getElementById(`count-${stage}`);
            if (col) col.innerHTML = "";
            if (countEl) countEl.innerText = "0";
        });

        const stageCounts = {};
        stages.forEach(s => stageCounts[s] = 0);

        this.jobs.forEach(job => {
            const app = job.application || {};
            const stage = app.status || "WISHLIST";
            if (stageCounts[stage] !== undefined) stageCounts[stage]++;

            const col = document.getElementById(`col-${stage}`);
            if (!col) return;

            const card = document.createElement("div");
            card.className = "kanban-card";
            card.draggable = true;
            card.dataset.jobId = job.id;

            card.addEventListener("dragstart", (e) => {
                e.dataTransfer.setData("text/plain", job.id);
            });

            const hasScreenshot = Boolean(app.submission_screenshot);

            card.innerHTML = `
                <div class="kanban-card-top">
                    <div class="kanban-company">${job.company}</div>
                    <span class="badge badge-cyan text-xs">${job.match_score}%</span>
                </div>
                <h5>${job.title}</h5>
                <div class="text-xs text-muted mt-2">
                    <i class="fa-solid fa-globe"></i> ${job.platform} &bull; ${job.salary}
                </div>
                <div class="kanban-card-actions">
                    <button class="btn btn-sm btn-ghost" onclick="app.openHitlModal(${job.id})" title="Review & Customize">
                        <i class="fa-solid fa-file-pen"></i> Customize
                    </button>
                    ${hasScreenshot ? `
                        <button class="btn btn-sm btn-outline" onclick="app.viewScreenshot('${app.submission_screenshot}', '${job.company}')" title="View Submission Proof">
                            <i class="fa-solid fa-camera text-cyan"></i> Proof
                        </button>
                    ` : `
                        <button class="btn btn-sm btn-primary" onclick="app.triggerApplySingle(${job.id})" title="Submit via Browser Agent">
                            <i class="fa-solid fa-paper-plane"></i> Apply
                        </button>
                    `}
                </div>
            `;
            col.appendChild(card);
        });

        // Update column counters
        stages.forEach(stage => {
            const countEl = document.getElementById(`count-${stage}`);
            if (countEl) countEl.innerText = stageCounts[stage] || "0";
        });

        // Setup drop zones
        document.querySelectorAll(".kanban-column").forEach(col => {
            col.ondragover = (e) => e.preventDefault();
            col.ondrop = async (e) => {
                e.preventDefault();
                const jobId = e.dataTransfer.getData("text/plain");
                const targetStage = col.dataset.stage;
                if (jobId && targetStage) {
                    await this.updateJobStage(parseInt(jobId), targetStage);
                }
            };
        });
    }

    async updateJobStage(jobId, newStage) {
        try {
            await fetch(`/api/jobs/${jobId}/application`, {
                method: "PUT",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ status: newStage })
            });
            this.showToast(`Updated application stage to ${newStage.replace("_", " ")}`, "success");
            this.loadJobs();
            this.loadStats();
        } catch (e) {
            console.error("Error updating stage:", e);
        }
    }

    // ----------------------------------------------------
    // Recruiter Email Sync & Simulation
    // ----------------------------------------------------
    async loadEmails() {
        try {
            const res = await fetch("/api/emails");
            this.emails = await res.json();

            document.getElementById("email-badge-count").innerText = this.emails.length;
            document.getElementById("email-total-count").innerText = `${this.emails.length} Messages`;

            this.renderEmailsTable();
            this.renderOverviewEmails();
        } catch (e) {
            console.error("Error loading emails:", e);
        }
    }

    renderEmailsTable() {
        const tbody = document.getElementById("email-table-body");
        if (!tbody) return;

        const badgeMap = {
            CONFIRMATION: "badge-indigo",
            ASSESSMENT: "badge-amber",
            INTERVIEW: "badge-emerald",
            OFFER: "badge-purple",
            REJECTION: "badge-rose",
            GENERAL: "badge-cyan"
        };

        let html = "";
        this.emails.forEach(em => {
            const dateStr = em.received_at ? new Date(em.received_at).toLocaleString() : "Just now";
            html += `
                <tr>
                    <td><span class="badge ${badgeMap[em.classification] || 'badge-cyan'}">${em.classification}</span></td>
                    <td><strong>${em.matched_company || em.sender.split("@")[1] || "Employer"}</strong></td>
                    <td>
                        <div style="font-weight:600;color:#fff;">${em.subject}</div>
                        <div class="text-xs text-muted" style="max-width:500px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${em.snippet}</div>
                    </td>
                    <td class="text-xs text-muted">${dateStr}</td>
                    <td>
                        <button class="btn btn-sm btn-ghost" onclick="app.showToast('Email verified and synced with active application.', 'success')">
                            <i class="fa-solid fa-check text-emerald"></i> Linked
                        </button>
                    </td>
                </tr>
            `;
        });
        tbody.innerHTML = html;
    }

    renderOverviewEmails() {
        const list = document.getElementById("overview-email-list");
        if (!list) return;

        const badgeMap = {
            CONFIRMATION: "badge-indigo",
            ASSESSMENT: "badge-amber",
            INTERVIEW: "badge-emerald",
            OFFER: "badge-purple",
            REJECTION: "badge-rose",
        };

        let html = "";
        this.emails.slice(0, 4).forEach(em => {
            const dateStr = em.received_at ? new Date(em.received_at).toLocaleTimeString() : "";
            html += `
                <div class="email-preview-item">
                    <span class="badge ${badgeMap[em.classification] || 'badge-cyan'}">${em.classification}</span>
                    <div class="email-info">
                        <h5>${em.matched_company || "Recruiter"} &bull; ${em.subject}</h5>
                        <p>${em.snippet}</p>
                    </div>
                    <span class="email-time">${dateStr}</span>
                </div>
            `;
        });
        list.innerHTML = html || '<div class="text-muted text-sm p-4">No recruiter emails recorded yet.</div>';
    }

    async syncEmails() {
        this.showToast("Polling recruiter inboxes via IMAP SSL...", "success");
        try {
            const res = await fetch("/api/emails/sync", { method: "POST" });
            const result = await res.json();
            this.showToast(result.message || "Inbox sync complete.", "success");
            this.loadAllData();
        } catch (e) {
            this.showToast("Email sync request failed.", "error");
        }
    }

    async simulateEmail(scenario) {
        try {
            const res = await fetch("/api/emails/simulate", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ scenario: scenario })
            });
            const result = await res.json();
            this.showToast(`Simulated incoming email from ${result.matched_company}: ${result.classification}`, "success");
            this.loadAllData();
        } catch (e) {
            this.showToast("Simulation error.", "error");
        }
    }

    // ----------------------------------------------------
    // Actions: Job Import, HITL Review, Apply Trigger
    // ----------------------------------------------------
    async importJobUrl() {
        const input = document.getElementById("input-import-url");
        const url = input.value.trim();
        if (!url) {
            this.showToast("Please enter a job posting URL.", "error");
            return;
        }

        this.showToast("Scouting job page and extracting requirements...", "success");
        try {
            const res = await fetch("/api/jobs/import-url", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ url: url })
            });
            const job = await res.json();
            input.value = "";
            this.showToast(`Scouted ${job.title} at ${job.company}! Match score: ${job.match_score}%`, "success");
            this.loadAllData();
            this.openHitlModal(job.id);
        } catch (e) {
            this.showToast("Failed to parse job URL.", "error");
        }
    }

    openNewJobModal() {
        document.getElementById("new-job-modal").classList.add("active");
    }

    async submitNewJob() {
        const title = document.getElementById("new-job-title").value;
        const company = document.getElementById("new-job-company").value;
        const location = document.getElementById("new-job-location").value;
        const platform = document.getElementById("new-job-platform").value;
        const url = document.getElementById("new-job-url").value;
        const description = document.getElementById("new-job-desc").value;

        try {
            const res = await fetch("/api/jobs", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    title, company, location, platform, url, description
                })
            });
            const job = await res.json();
            this.closeModal("new-job-modal");
            this.showToast(`Created target position: ${title} at ${company}`, "success");
            this.loadAllData();
        } catch (e) {
            this.showToast("Error creating job listing.", "error");
        }
    }

    async openHitlModal(jobId) {
        this.currentEditingJobId = jobId;
        const job = this.jobs.find(j => j.id === jobId);
        if (!job) return;

        const app = job.application || {};
        document.getElementById("hitl-job-title").innerText = `${job.title} at ${job.company}`;
        document.getElementById("hitl-company-loc").innerText = `${job.company} • ${job.location} • ${job.job_type} • ${job.salary}`;
        document.getElementById("hitl-match-score").innerText = `${job.match_score}% Match`;
        document.getElementById("hitl-platform-tag").innerText = `Platform: ${job.platform}`;

        // Skills & Reasons
        const skillsWrap = document.getElementById("hitl-skills-wrap");
        skillsWrap.innerHTML = (job.required_skills || []).map(s => `<span class="skill-tag">${s}</span>`).join(" ");

        const reasonsList = document.getElementById("hitl-reasons-list");
        reasonsList.innerHTML = (job.match_reasons || []).map(r => `<li>${r}</li>`).join("");

        document.getElementById("hitl-jd-snippet").innerText = job.description;
        document.getElementById("hitl-cover-letter").value = app.tailored_cover_letter || "";

        // Custom Answers
        const qaContainer = document.getElementById("hitl-custom-answers-container");
        const customAnswers = app.custom_answers || {};
        let qaHtml = "";
        Object.entries(customAnswers).forEach(([q, a]) => {
            qaHtml += `
                <div class="mb-2">
                    <label class="text-xs text-muted">${q}</label>
                    <input type="text" class="hitl-qa-input" data-question="${q}" value="${a}" />
                </div>
            `;
        });
        qaContainer.innerHTML = qaHtml || '<div class="text-muted text-xs">No custom screening questions detected for this platform.</div>';

        document.getElementById("hitl-modal").classList.add("active");
    }

    async saveHitlDraft() {
        if (!this.currentEditingJobId) return;

        const coverLetter = document.getElementById("hitl-cover-letter").value;
        const customAnswers = {};
        document.querySelectorAll(".hitl-qa-input").forEach(inp => {
            customAnswers[inp.dataset.question] = inp.value;
        });

        try {
            await fetch(`/api/jobs/${this.currentEditingJobId}/application`, {
                method: "PUT",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    tailored_cover_letter: coverLetter,
                    custom_answers: customAnswers
                })
            });
            this.showToast("Saved customized draft successfully!", "success");
            this.closeModal("hitl-modal");
            this.loadJobs();
        } catch (e) {
            this.showToast("Failed to save draft.", "error");
        }
    }

    async approveAndApplyHitl() {
        await this.saveHitlDraft();
        const jobId = this.currentEditingJobId;
        this.closeModal("hitl-modal");
        await this.triggerApplySingle(jobId);
    }

    async triggerApplySingle(jobId) {
        const job = this.jobs.find(j => j.id === jobId);
        const company = job ? job.company : "employer";
        this.showToast(`Launching Playwright Browser Agent for ${company}...`, "success");
        this.switchTab("terminal");

        try {
            await fetch(`/api/jobs/${jobId}/apply`, { method: "POST" });
        } catch (e) {
            this.showToast("Application dispatch failed.", "error");
        }
    }

    async triggerBatchApply() {
        this.showToast("Triggering autonomous batch runner...", "success");
        this.switchTab("terminal");
        try {
            await fetch("/api/jobs/batch-apply", { method: "POST" });
        } catch (e) {
            this.showToast("Batch applicator error.", "error");
        }
    }

    downloadTailoredPdf() {
        if (!this.currentEditingJobId) return;
        const job = this.jobs.find(j => j.id === this.currentEditingJobId);
        if (!job) return;
        const name = this.profile && this.profile.full_name ? this.profile.full_name : "Candidate";
        const safeName = name.replace(/\s+/g, "_").replace(/[^a-zA-Z0-9_-]/g, "");
        const safeCompany = job.company.replace(/[^a-zA-Z0-9_-]/g, "");
        const filename = `${safeName}_Resume_${safeCompany}.pdf`;
        window.open(`/data/resumes/${filename}`, "_blank");
    }

    viewScreenshot(screenshotUrl, company) {
        document.getElementById("modal-screenshot-title").innerText = `Submission Proof: ${company}`;
        document.getElementById("modal-screenshot-img").src = screenshotUrl;
        document.getElementById("screenshot-modal").classList.add("active");
    }

    addScreenshotToGallery(company, screenshotUrl) {
        const gallery = document.getElementById("screenshots-gallery");
        if (!gallery) return;

        const placeholder = gallery.querySelector(".empty-placeholder");
        if (placeholder) placeholder.remove();

        const card = document.createElement("div");
        card.className = "proof-card";
        card.onclick = () => this.viewScreenshot(screenshotUrl, company);
        card.innerHTML = `
            <img src="${screenshotUrl}" alt="Proof" />
            <div class="proof-card-info">
                <strong>${company}</strong>
                <span class="text-xs text-muted block">Proof captured at ${new Date().toLocaleTimeString()}</span>
            </div>
        `;
        gallery.prepend(card);
    }

    closeModal(modalId) {
        document.getElementById(modalId)?.classList.remove("active");
    }

    // ----------------------------------------------------
    // Settings Save & Load
    // ----------------------------------------------------
    async loadSettings() {
        try {
            const res = await fetch("/api/settings");
            this.settings = await res.json();

            document.getElementById("set-autonomous-mode").checked = this.settings.autonomous_mode;
            document.getElementById("set-min-match").value = this.settings.auto_apply_min_match;
            document.getElementById("match-score-val").innerText = `${this.settings.auto_apply_min_match}%`;
            document.getElementById("set-stealth-delay").value = this.settings.stealth_delay_sec;
            document.getElementById("set-imap-enabled").checked = this.settings.imap_enabled;
            document.getElementById("set-imap-server").value = this.settings.imap_server || "";
            document.getElementById("set-imap-port").value = this.settings.imap_port || 993;
            document.getElementById("set-imap-user").value = this.settings.imap_username || "";

            const imapPassInput = document.getElementById("set-imap-pass");
            if (imapPassInput) {
                if (this.settings.has_imap_password) {
                    imapPassInput.value = "••••••••••••";
                } else {
                    imapPassInput.value = "";
                }
            }

            if (this.settings.imap_username) {
                document.getElementById("email-inbox-user-display").innerText = `Connected: ${this.settings.imap_username} (IMAP SSL)`;
            }

            // Populate LinkedIn UI
            const liCookieInput = document.getElementById("set-linkedin-cookie");
            if (liCookieInput && this.settings.has_linkedin_cookie) {
                liCookieInput.value = "••••••••••••••••••••••••";
            }
            const liUserInput = document.getElementById("set-linkedin-user");
            if (liUserInput && this.settings.linkedin_username) {
                liUserInput.value = this.settings.linkedin_username;
            }
            const liBadge = document.getElementById("linkedin-conn-badge");
            if (liBadge) {
                if (this.settings.linkedin_connected) {
                    liBadge.className = "badge badge-emerald";
                    liBadge.innerHTML = '<i class="fa-solid fa-circle-check"></i> Session Ready';
                } else {
                    liBadge.className = "badge badge-amber";
                    liBadge.innerHTML = '<i class="fa-solid fa-circle-exclamation"></i> Session Not Configured';
                }
            }
        } catch (e) {
            console.error("Error loading settings:", e);
        }
    }

    // ----------------------------------------------------
    // LinkedIn Direct Copilot Handlers
    // ----------------------------------------------------
    toggleCookieGuide() {
        const box = document.getElementById("cookie-guide-box");
        if (box) {
            box.style.display = box.style.display === "none" ? "block" : "none";
        }
    }

    async saveLinkedInCreds() {
        const cookie = document.getElementById("set-linkedin-cookie").value.trim();
        const user = document.getElementById("set-linkedin-user").value.trim();
        const pass = document.getElementById("set-linkedin-pass").value;

        const payload = {};
        if (cookie && cookie !== "••••••••••••••••••••••••") payload.linkedin_li_at_cookie = cookie;
        if (user) payload.linkedin_username = user;
        if (pass && pass !== "••••••••••••") payload.linkedin_password = pass;

        this.showToast("Saving LinkedIn configuration...", "info");
        try {
            const res = await fetch("/api/settings", {
                method: "PUT",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });
            this.settings = await res.json();
            this.showToast("LinkedIn credentials saved successfully!", "success");
            this.loadSettings();
        } catch (e) {
            this.showToast("Error saving LinkedIn settings.", "error");
        }
    }

    async testLinkedInConnection() {
        this.showToast("Testing LinkedIn session authentication...", "info");
        try {
            const res = await fetch("/api/linkedin/test-connection", { method: "POST" });
            const data = await res.json();
            if (data.connected) {
                this.showToast(data.message || "Connected to LinkedIn!", "success");
                const badge = document.getElementById("linkedin-conn-badge");
                if (badge) {
                    badge.className = "badge badge-emerald";
                    badge.innerHTML = `<i class="fa-solid fa-circle-check"></i> Connected: ${data.profile_name || 'Valid'}`;
                }
            } else {
                this.showToast(data.message || "Connection check failed.", "error");
            }
        } catch (e) {
            this.showToast("LinkedIn connection check failed.", "error");
        }
    }

    async searchLinkedInJobs() {
        const query = document.getElementById("linkedin-search-query")?.value.trim() || "Python AI Engineer";
        const dateFilter = document.getElementById("linkedin-date-filter")?.value || "past_week";
        const easyApplyOnly = document.getElementById("linkedin-easy-apply-toggle")?.checked ?? true;

        this.showToast(`Scouting LinkedIn for 100% Remote "${query}" (Easy Apply)...`, "info");
        try {
            const res = await fetch("/api/linkedin/search-jobs", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    keywords: query,
                    date_filter: dateFilter,
                    easy_apply_only: easyApplyOnly,
                    limit: 6
                })
            });
            const data = await res.json();
            this.renderLinkedInJobs(data.results || []);
            this.showToast(`Discovered ${data.count} remote positions on LinkedIn!`, "success");
            this.loadAllData();
        } catch (e) {
            this.showToast("Error searching LinkedIn remote jobs.", "error");
        }
    }

    renderLinkedInJobs(jobs) {
        const grid = document.getElementById("linkedin-jobs-grid");
        const countBadge = document.getElementById("linkedin-jobs-count");
        if (!grid) return;

        if (countBadge) countBadge.innerText = `${jobs.length} Positions`;

        if (!jobs.length) {
            grid.innerHTML = `<div class="text-sm text-muted p-4">No LinkedIn positions found. Click "Search LinkedIn Remote" above.</div>`;
            return;
        }

        let html = "";
        jobs.forEach(job => {
            const skillsBadges = (job.required_skills || []).map(s => `<span class="badge badge-purple text-xs">${s}</span>`).join(" ");
            html += `
                <div class="job-card">
                    <div class="job-card-header">
                        <div>
                            <h4>${job.title}</h4>
                            <div class="job-card-company"><i class="fa-brands fa-linkedin text-cyan"></i> ${job.company} &bull; ${job.location}</div>
                        </div>
                        <div class="job-match-badge">
                            <span class="match-percentage">${job.match_score || 95}%</span>
                            <span class="match-label">Match</span>
                        </div>
                    </div>
                    <div class="job-card-body">
                        <div class="job-salary text-xs text-muted mb-2"><i class="fa-solid fa-money-bill-wave text-emerald"></i> ${job.salary || '$160,000 - $210,000'} &bull; 100% Remote</div>
                        <p class="job-desc-snippet">${job.description ? job.description.substring(0, 180) + '...' : ''}</p>
                        <div class="job-skills-tags mt-2">
                            ${skillsBadges}
                        </div>
                    </div>
                    <div class="job-card-footer">
                        <span class="badge badge-cyan"><i class="fa-solid fa-bolt"></i> Easy Apply</span>
                        <div style="display:flex;gap:6px;">
                            <button class="btn btn-sm btn-outline" onclick="app.openHitlModal(${job.id})">
                                <i class="fa-solid fa-file-pen"></i> Review
                            </button>
                            <button class="btn btn-sm btn-primary" onclick="app.applyLinkedInJob(${job.id})">
                                <i class="fa-brands fa-linkedin"></i> Easy Apply
                            </button>
                        </div>
                    </div>
                </div>
            `;
        });
        grid.innerHTML = html;
    }

    async applyLinkedInJob(jobId) {
        this.showToast("Launching Playwright LinkedIn Easy Apply agent...", "info");
        this.switchTab("terminal");
        try {
            const res = await fetch(`/api/linkedin/apply/${jobId}`, { method: "POST" });
            const data = await res.json();
            this.showToast(data.message || "LinkedIn Easy Apply started!", "success");
        } catch (e) {
            this.showToast("Failed to dispatch LinkedIn Easy Apply.", "error");
        }
    }

    async batchApplyLinkedIn() {
        this.showToast("🚀 Initiating Batch LinkedIn Easy Apply for all matching positions...", "success");
        this.switchTab("terminal");
        try {
            // Scout first to ensure fresh pool
            await this.searchLinkedInJobs();
            const res = await fetch("/api/jobs/batch-apply", {
                method: "POST",
                headers: { "Content-Type": "application/json" }
            });
            const data = await res.json();
            this.showToast(data.message || "Batch applicator running!", "success");
        } catch (e) {
            this.showToast("Error starting batch apply.", "error");
        }
    }

    async saveSettings() {
        const payload = {
            autonomous_mode: document.getElementById("set-autonomous-mode").checked,
            auto_apply_min_match: parseInt(document.getElementById("set-min-match").value),
            stealth_delay_sec: parseFloat(document.getElementById("set-stealth-delay").value),
            imap_enabled: document.getElementById("set-imap-enabled").checked,
            imap_server: document.getElementById("set-imap-server").value,
            imap_port: parseInt(document.getElementById("set-imap-port").value),
            imap_username: document.getElementById("set-imap-user").value,
        };

        const pass = document.getElementById("set-imap-pass").value;
        if (pass && pass !== "••••••••••••") {
            payload.imap_password = pass;
        }

        try {
            const res = await fetch("/api/settings", {
                method: "PUT",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });
            this.settings = await res.json();
            this.showToast("System settings saved successfully!", "success");
        } catch (e) {
            this.showToast("Failed to save settings.", "error");
        }
    }

    // ----------------------------------------------------
    // Live Job Search Discovery Methods
    // ----------------------------------------------------
    async searchLiveJobs(presetQuery) {
        const queryInput = document.getElementById("input-live-query");
        const query = presetQuery || (queryInput ? queryInput.value.trim() : "") || "Python";
        if (queryInput && presetQuery) queryInput.value = presetQuery;

        this.showToast(`Scouting live job boards for "${query}"...`, "success");
        try {
            const res = await fetch(`/api/scout/search?query=${encodeURIComponent(query)}&limit=6`);
            const data = await res.json();
            const results = data.results || [];

            const container = document.getElementById("live-discovered-container");
            const grid = document.getElementById("live-discovered-grid");
            if (!container || !grid) return;

            if (results.length === 0) {
                this.showToast("No live positions found for this query.", "info");
                return;
            }

            let html = "";
            results.forEach((job, idx) => {
                const tags = (job.tags || []).slice(0, 4);
                const safeJobJson = encodeURIComponent(JSON.stringify(job));
                html += `
                    <div class="job-card" style="border-top: 3px solid var(--amber);">
                        <div>
                            <div class="job-card-top">
                                <div class="job-title-wrap">
                                    <h4>${job.title}</h4>
                                    <div class="job-company">${job.company}</div>
                                </div>
                                <span class="badge badge-amber"><i class="fa-solid fa-satellite-dish"></i> Live</span>
                            </div>
                            <div class="job-meta-row">
                                <span><i class="fa-solid fa-location-dot"></i> ${job.location}</span>
                                <span><i class="fa-solid fa-money-bill-wave"></i> ${job.salary}</span>
                            </div>
                            <p class="text-xs text-muted mb-2" style="max-height:60px;overflow:hidden;text-overflow:ellipsis;">
                                ${job.description.slice(0, 160)}...
                            </p>
                            <div class="job-skills-tags">
                                ${tags.map(t => `<span class="skill-tag">${t}</span>`).join("")}
                            </div>
                        </div>
                        <div class="job-card-footer">
                            <span class="badge badge-cyan">${job.platform}</span>
                            <button class="btn btn-sm btn-primary" onclick="app.ingestDiscoveredJob('${safeJobJson}')">
                                <i class="fa-solid fa-plus"></i> Import & Track
                            </button>
                        </div>
                    </div>
                `;
            });

            grid.innerHTML = html;
            container.style.display = "block";
            this.showToast(`Found ${results.length} live positions for "${query}"!`, "success");
        } catch (e) {
            this.showToast("Error searching live jobs.", "error");
        }
    }

    async ingestDiscoveredJob(encodedJobData) {
        try {
            const jobData = JSON.parse(decodeURIComponent(encodedJobData));
            this.showToast(`Importing ${jobData.title} at ${jobData.company}...`, "success");

            const res = await fetch("/api/scout/ingest", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(jobData)
            });
            const created = await res.json();
            this.showToast(`Added ${created.title} with ${created.match_score}% match score!`, "success");
            this.loadAllData();
            this.openHitlModal(created.id);
        } catch (e) {
            this.showToast("Failed to import position.", "error");
        }
    }

    // ----------------------------------------------------
    // Master Resume Onboarding & Campaign Methods
    // ----------------------------------------------------
    async uploadMasterResume(file) {
        const formData = new FormData();
        formData.append("file", file);

        this.showToast(`Parsing resume: ${file.name}...`, "success");
        try {
            const res = await fetch("/api/profile/upload-resume", {
                method: "POST",
                body: formData
            });
            const data = await res.json();
            if (data.success) {
                this.showToast(`Resume parsed for ${data.profile.full_name}! Extracted ${data.extracted_skills.length} skills.`, "success");
                const statusEl = document.getElementById("active-resume-status");
                if (statusEl) statusEl.innerHTML = `&bull; <strong>${data.profile.full_name}</strong> (${data.extracted_skills.slice(0, 4).join(", ")})`;
                this.loadAllData();
            } else {
                this.showToast(data.detail || "Error parsing resume.", "error");
            }
        } catch (e) {
            this.showToast("Failed to upload resume.", "error");
        }
    }

    openPasteResumeModal() {
        document.getElementById("paste-resume-modal").classList.add("active");
    }

    async submitPastedResume() {
        const text = document.getElementById("input-pasted-resume-text").value.trim();
        if (!text) return;

        this.showToast("Parsing resume text with AI engine...", "success");
        try {
            const res = await fetch("/api/profile/paste-resume", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ raw_text: text })
            });
            const data = await res.json();
            this.closeModal("paste-resume-modal");
            this.showToast(`Updated profile for ${data.profile.full_name}!`, "success");
            this.loadAllData();
        } catch (e) {
            this.showToast("Error processing resume text.", "error");
        }
    }

    async startRemoteJobCampaign() {
        const queryInput = document.getElementById("campaign-query");
        const query = (queryInput ? queryInput.value.trim() : "") || "Python Remote";

        this.showToast(`🚀 Launching 100% Remote Job Campaign for "${query}"...`, "success");
        this.switchTab("terminal");

        try {
            const res = await fetch("/api/campaign/start-remote", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    query: query,
                    limit: 5,
                    auto_apply: true,
                    dry_run: false
                })
            });
            const data = await res.json();
            this.showToast(data.message || "Remote campaign dispatched!", "success");
        } catch (e) {
            this.showToast("Campaign dispatch error.", "error");
        }
    }

    // ----------------------------------------------------
    // Toast Notification Utility
    // ----------------------------------------------------
    showToast(message, type = "info") {
        const container = document.getElementById("toast-container");
        if (!container) return;

        const toast = document.createElement("div");
        toast.className = `toast ${type}`;
        const icon = type === "success" ? "fa-circle-check" : type === "error" ? "fa-circle-xmark" : "fa-circle-info";
        toast.innerHTML = `<i class="fa-solid ${icon}"></i> <span>${message}</span>`;
        container.appendChild(toast);

        setTimeout(() => {
            toast.style.opacity = "0";
            toast.style.transform = "translateX(100%)";
            setTimeout(() => toast.remove(), 300);
        }, 4000);
    }
}

// Global App Instance
window.app = new ApplyFlowApp();
