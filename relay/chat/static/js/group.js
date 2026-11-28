(function () {
    const list = document.getElementById("id_members")
    if (!list) return

    const rows = [...list.children]                 // каждый div это один пользователь

    // Цвет кружка зависит от имени: одинаковые имена получают одинаковый цвет
    function colorFor(text) {
        let h = 0
        for (const ch of text) h = (h * 31 + ch.charCodeAt(0)) % 360
        return `hsl(${h}, 55%, 48%)`
    }

    rows.forEach(row => {
        const label = row.querySelector("label")
        const input = label.querySelector("input")
        const name = label.textContent.trim()

        // Настоящий аватар, если у флажка есть data-avatar, иначе кружок с первой буквой
        let avatar
        if (input.dataset.avatar) {
            avatar = document.createElement("img")
            avatar.src = input.dataset.avatar
            avatar.alt = ""
            avatar.loading = "lazy"
        } else {
            avatar = document.createElement("span")
            avatar.textContent = (name[0] || "?").toUpperCase()
            avatar.style.background = colorFor(name)
        }
        avatar.className = "pick-avatar"
        avatar.setAttribute("aria-hidden", "true")

        const text = document.createElement("span")
        text.className = "pick-name"
        text.textContent = name

        label.replaceChildren(input, avatar, text)  // input переносится вместе с состоянием
        row.dataset.search = name.toLowerCase()
    })

    // Панель над списком: поиск и счётчик выбранных
    const tools = document.createElement("div")
    tools.className = "pick-tools"
    tools.innerHTML =
        '<input type="search" class="pick-search" placeholder="Search users…" aria-label="Search users" autocomplete="off">' +
        '<span class="pick-count" aria-live="polite">Selected: 0</span>'
    list.before(tools)

    const empty = document.createElement("p")
    empty.className = "pick-empty"
    empty.textContent = "No users found"
    empty.hidden = true
    list.after(empty)

    const search = tools.querySelector(".pick-search")
    const count = tools.querySelector(".pick-count")

    function updateCount() {
        const n = list.querySelectorAll("input:checked").length
        count.textContent = `Selected: ${n}`
        count.classList.toggle("is-active", n > 0)
    }

    search.addEventListener("input", () => {
        const q = search.value.trim().toLowerCase()
        let visible = 0
        rows.forEach(row => {
            const show = !q || row.dataset.search.includes(q)
            row.hidden = !show
            if (show) visible++
        })
        empty.hidden = visible !== 0
    })

    // Enter в поиске не должен отправлять форму
    search.addEventListener("keydown", e => { if (e.key === "Enter") e.preventDefault() })

    list.addEventListener("change", updateCount)
    updateCount()                                   // форма могла вернуться с ошибкой и уже иметь отметки
})()