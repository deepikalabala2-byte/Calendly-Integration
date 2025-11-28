document.getElementById("check-btn").addEventListener("click", async () => {
    const date = document.getElementById("date").value;
    const type = document.getElementById("appointment_type").value;
    const slotsList = document.getElementById("slots-list");
    const noSlotsMsg = document.getElementById("no-slots-msg");

    slotsList.innerHTML = "";
    noSlotsMsg.style.display = "none";

    if (!date || !type) {
        alert("Please select date and appointment type");
        return;
    }

    try {
        const res = await fetch(`/api/calendly/availability?date=${date}&appointment_type=${type}`);
        if (!res.ok) throw new Error("Error fetching availability");
        const data = await res.json();

        if (data.slots.length === 0) {
            noSlotsMsg.style.display = "block";
            return;
        }

        data.slots.forEach(slot => {
            const li = document.createElement("li");
            li.textContent = `${slot.start} - ${slot.end} (${slot.available ? "Available" : "Booked"})`;
            slotsList.appendChild(li);
        });

    } catch (err) {
        alert(err.message);
    }
});
