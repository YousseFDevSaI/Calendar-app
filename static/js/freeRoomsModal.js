class FreeRoomsModal {
    constructor() {
        this.createModal();
        this.bindEvents();
    }

    createModal() {
        const modalHtml = `
            <div id="freeRoomsModal" class="modal fade" tabindex="-1">
                <div class="modal-dialog">
                    <div class="modal-content">
                        <div class="modal-header">
                            <h5 class="modal-title">Free Rooms</h5>
                            <button type="button" class="btn-close" data-bs-dismiss="modal"></button>
                        </div>
                        <div class="modal-body">
                            <div class="mb-3">
                                <label for="buildingSelect" class="form-label">Building:</label>
                                <select class="form-select" id="buildingSelect">
                                    <!-- Will be populated dynamically -->
                                </select>
                            </div>
                            <div class="mb-3">
                                <label for="dateSelect" class="form-label">Date:</label>
                                <input type="date" class="form-control" id="dateSelect">
                            </div>
                            <div id="freeRoomsResult" class="mt-3">
                                <h6>Available Rooms:</h6>
                                <div class="time-range text-muted small mb-2"></div>
                                <div class="rooms-list"></div>
                                <div class="total-count mt-2"></div>
                            </div>
                        </div>
                        <div class="modal-footer">
                            <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">Close</button>
                            <button type="button" class="btn btn-primary" id="searchFreeRooms">Search</button>
                        </div>
                    </div>
                </div>
            </div>
        `;

        document.body.insertAdjacentHTML('beforeend', modalHtml);
        this.modal = new bootstrap.Modal(document.getElementById('freeRoomsModal'));
    }

    bindEvents() {
        const searchButton = document.getElementById('searchFreeRooms');
        searchButton.addEventListener('click', () => this.searchFreeRooms());

        // Modified toolbar button addition
        setTimeout(() => {
            const calendarToolbar = document.querySelector('.fc-header-toolbar .fc-toolbar-chunk:last-child');
            if (calendarToolbar) {
                const freeRoomsButton = document.createElement('button');
                freeRoomsButton.type = 'button';
                freeRoomsButton.className = 'fc-button fc-button-primary';
                freeRoomsButton.style.marginLeft = '5px';
                freeRoomsButton.innerHTML = 'Find Free Rooms';
                freeRoomsButton.addEventListener('click', () => this.showModal());
                calendarToolbar.appendChild(freeRoomsButton);
            } else {
                console.error('Calendar toolbar not found');
            }
        }, 500); // Give calendar time to initialize

        // Populate building select on modal show
        document.getElementById('freeRoomsModal').addEventListener('show.bs.modal', () => {
            this.populateBuildingSelect();
            document.getElementById('dateSelect').valueAsDate = new Date();
        });
    }

    async populateBuildingSelect() {
        const buildingSelect = document.getElementById('buildingSelect');
        // Get unique building codes from your existing events
        const events = await this.getExistingEvents();
        const buildings = [...new Set(events.map(event => event.branch))];
        
        buildingSelect.innerHTML = buildings
            .map(building => `<option value="${building}">${building}</option>`)
            .join('');
    }

    async searchFreeRooms() {
        const buildingCode = document.getElementById('buildingSelect').value;
        const date = document.getElementById('dateSelect').value;

        try {
            const response = await fetch('/free-rooms', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    building_code: buildingCode,
                    date: date
                })
            });

            const data = await response.json();
            this.displayResults(data);
        } catch (error) {
            console.error('Error fetching free rooms:', error);
            this.displayError('Failed to fetch free rooms');
        }
    }

    displayResults(data) {
        const resultDiv = document.getElementById('freeRoomsResult');
        const roomsList = resultDiv.querySelector('.rooms-list');
        const timeRange = resultDiv.querySelector('.time-range');
        const totalCount = resultDiv.querySelector('.total-count');

        timeRange.textContent = `Time Range: ${data.time_range}`;
        
        if (data.free_rooms.length > 0) {
            roomsList.innerHTML = data.free_rooms
                .map(room => `<div class="room-item">${room}</div>`)
                .join('');
        } else {
            roomsList.innerHTML = '<div class="text-muted">No free rooms available</div>';
        }

        totalCount.textContent = `Total Free Rooms: ${data.total_free}`;
    }

    displayError(message) {
        const resultDiv = document.getElementById('freeRoomsResult');
        resultDiv.innerHTML = `<div class="alert alert-danger">${message}</div>`;
    }

    showModal() {
        this.modal.show();
    }

    async getExistingEvents() {
        // You might need to adjust this to match your actual events fetching logic
        const response = await fetch('/events', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({})
        });
        return await response.json();
    }
} 