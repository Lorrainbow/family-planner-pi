function getQueryParam(name) {
    const params = new URLSearchParams(window.location.search);
    return params.get(name);
}

function setCurrentUser(user) {
    if (user) {
        localStorage.setItem('currentUser', user);
    }
}

function getCurrentUser() {
    return localStorage.getItem('currentUser');
}

function setBadge(element, count) {
    if (!element) return;
    if (count > 0) {
        element.textContent = count;
        element.classList.add('visible');
    } else {
        element.textContent = '';
        element.classList.remove('visible');
    }
}

function updateHomePageBadges(userName) {
    const tasksBadge = document.getElementById('tasksCount');
    const messagesBadge = document.getElementById('messagesCount');
    const shoppingBadge = document.getElementById('shoppingCount');

    if (!userName) {
        setBadge(tasksBadge, 0);
        setBadge(messagesBadge, 0);
        setBadge(shoppingBadge, 0);
        return;
    }

    fetch('/api/tasks')
        .then(r => r.json())
        .then(tasks => {
            const activeTasks = tasks.filter(task => task.assignedTo === userName && !task.completed);
            setBadge(tasksBadge, activeTasks.length);
        })
        .catch(() => setBadge(tasksBadge, 0));

    const storedMessages = JSON.parse(localStorage.getItem('messages')) || [];
    const inboxMessages = storedMessages.filter(message => message.to === userName);
    setBadge(messagesBadge, inboxMessages.length);

    const storedItems = JSON.parse(localStorage.getItem('shoppingList')) || [];
    setBadge(shoppingBadge, storedItems.length);
}

// --- Camera-driven login -------------------------------------------------
// The AI camera recognises a family member and POSTs their name to
// /api/login on the Flask backend (see camera_detection.py / test_camera.py).
// That endpoint just holds the most recent recognised name in memory -- it
// does NOT set any cookie or session. While nobody is logged in on this
// browser, we poll it; the moment it reports a name, we feed it through the
// exact same setCurrentUser() + redirect path that the ?user= query param
// already uses, so every existing page/link/badge keeps working unchanged.
const CAMERA_LOGIN_POLL_MS = 3000;
let cameraLoginPollTimer = null;

function pollForCameraLogin() {
    fetch('/api/session/current')
        .then(r => r.json())
        .then(data => {
            if (data.name && !getCurrentUser()) {
                stopCameraLoginPolling();
                setCurrentUser(data.name);
                window.location.href = `/index.html?user=${encodeURIComponent(data.name)}`;
            }
        })
        .catch(() => {
            // Backend not reachable / restarting -- just try again next tick.
        });
}

function startCameraLoginPolling() {
    if (cameraLoginPollTimer) return;
    pollForCameraLogin();
    cameraLoginPollTimer = setInterval(pollForCameraLogin, CAMERA_LOGIN_POLL_MS);
}

function stopCameraLoginPolling() {
    if (cameraLoginPollTimer) {
        clearInterval(cameraLoginPollTimer);
        cameraLoginPollTimer = null;
    }
}
// ---------------------------------------------------------------------------

document.addEventListener('DOMContentLoaded', function() {
    // If the URL includes ?user=..., persist it for later pages.
    const urlUser = getQueryParam('user');
    if (urlUser) {
        setCurrentUser(urlUser);
    }

    const logoutBtn = document.getElementById('logoutBtn');
    if (logoutBtn) {
        logoutBtn.addEventListener('click', () => {
            localStorage.removeItem('currentUser');
            // Also clear the camera's recognised-user state, otherwise the
            // next poll on the home page logs the same person straight back
            // in if they're still standing in front of the camera.
            fetch('/api/logout', { method: 'POST' }).catch(() => {});
            window.location.href = '/';
        });
    }

    const currentUser = getCurrentUser();
    const currentPath = window.location.pathname;
    const protectedPaths = ['/shopping-list.html', '/tasks.html', '/messages.html', '/calendar.html'];

    if (!currentUser && protectedPaths.includes(currentPath)) {
        window.location.replace('/');
        return;
    }

    // Nobody logged in yet on this browser -- start watching for the camera
    // to recognise someone. Only makes sense on the (unauthenticated) home
    // page; protected pages already redirected away above.
    if (!currentUser) {
        startCameraLoginPolling();
    }

    if (logoutBtn) {
        logoutBtn.style.display = currentUser ? 'inline-block' : 'none';
    }
    if (currentUser) 
    {
        const shoppingLink = document.getElementById('shoppingLink');
        if (shoppingLink) {
            shoppingLink.href = `/shopping-list.html?user=${encodeURIComponent(currentUser)}`;
        }

        const tasksLink = document.getElementById('tasksLink');
        if (tasksLink) {
            tasksLink.href = `/tasks.html?user=${encodeURIComponent(currentUser)}`;
        }

        const messagesLink = document.getElementById('messagesLink');
        if (messagesLink) {
            messagesLink.href = `/messages.html?user=${encodeURIComponent(currentUser)}`;
        }

        const calendarLink = document.getElementById('calendarLink');
        if (calendarLink) {
            calendarLink.href = `/calendar.html?user=${encodeURIComponent(currentUser)}`;
        }

        
        const homeTitle = document.getElementById('homeTitle');
        const homeLogo = document.getElementById('homeLogo');
        const homeHref = `/index.html?user=${encodeURIComponent(currentUser)}`;
        if (homeTitle) {
            homeTitle.href = homeHref;
            homeTitle.innerHTML = `Underwood Planner (${currentUser})`;
        }
        
        if (homeLogo) {
            homeLogo.href = homeHref;
        }

        const userGreeting = document.getElementById('userGreeting');
        if (userGreeting) {
            userGreeting.textContent = `Signed in as: ${currentUser}`;
        }

        updateHomePageBadges(currentUser);
    }

    // Messages functionality (only if elements exist)
    const messageButton = document.getElementById('messageButton');
    const messageInput = document.getElementById('messageInput');
    const familyList = document.getElementById('familyList');

    if (messageButton) {
        messageButton.addEventListener('click', function() {
            const message = messageInput.value;
            if (message) {
                sendMessageToBackend(message);
                messageInput.value = '';
            }
        });
    }

    if (messageInput) {
        // Add any input listeners if needed
    }

    if (familyList) {
        // Update family list logic
    }

    const connectCalendarBtn = document.getElementById('connect-calendar-btn');
    const calendarStatus = document.getElementById('calendar-status');
    const calendarEventsList = document.getElementById('calendar-events-list');
    const calendarDebugOutput = document.getElementById('calendar-debug-output');
    const calendarTabs = document.querySelectorAll('.calendar-tab');

    if (connectCalendarBtn && calendarStatus && calendarEventsList) {
        let activeRange = 'today';

        function setActiveTab(range) {
            calendarTabs.forEach(tab => {
                tab.classList.toggle('active', tab.dataset.range === range);
            });
        }

        async function loadCalendarEvents(range = activeRange) {
            activeRange = range;
            setActiveTab(range);
            try {
                const response = await fetch(`/api/calendar/events?range=${encodeURIComponent(range)}`);
                const data = await response.json();
                if (calendarDebugOutput) {
                    calendarDebugOutput.textContent = JSON.stringify(data, null, 2);
                }
                calendarEventsList.innerHTML = '';
                if (!data.connected) {
                    calendarStatus.textContent = data.error ? `Google Calendar could not be loaded: ${data.error}` : 'Google Calendar is not connected yet.';
                    return;
                }
                const rangeLabel = range === 'tomorrow' ? 'tomorrow' : range === 'week' ? 'this week' : 'today';
                calendarStatus.textContent = `Connected to Google Calendar for ${rangeLabel}.`;
                if (!data.events || data.events.length === 0) {
                    const emptyItem = document.createElement('li');
                    emptyItem.textContent = `No events for ${rangeLabel}.`;
                    calendarEventsList.appendChild(emptyItem);
                    return;
                }
                data.events.forEach(event => {
                    const item = document.createElement('li');
                    item.className = 'calendar-event-item';
                    const summary = document.createElement('strong');
                    summary.textContent = event.summary;
                    const meta = document.createElement('div');
                    meta.textContent = `${event.start || 'No date'}${event.location ? ` • ${event.location}` : ''}`;
                    item.appendChild(summary);
                    item.appendChild(meta);
                    calendarEventsList.appendChild(item);
                });
            } catch (error) {
                calendarStatus.textContent = 'Unable to load calendar events.';
                console.error(error);
            }
        }

        calendarTabs.forEach(tab => {
            tab.addEventListener('click', () => loadCalendarEvents(tab.dataset.range));
        });

        connectCalendarBtn.addEventListener('click', async () => {
            try {
                const response = await fetch('/api/calendar/auth-url');
                const data = await response.json();
                window.location.href = data.authUrl;
            } catch (error) {
                calendarStatus.textContent = 'Unable to start Google sign-in.';
                console.error(error);
            }
        });

        loadCalendarEvents();
    }

    // Shopping List functionality (only if elements exist)
    const commonItemBtns = document.querySelectorAll('.common-item-btn');
    const customItemInput = document.getElementById('custom-item');
    const addCustomBtn = document.getElementById('add-custom-btn');
    const itemList = document.getElementById('item-list');
    const saveListBtn = document.getElementById('save-list-btn');
    const clearListBtn = document.getElementById('clear-list-btn');

    if (commonItemBtns.length > 0 && customItemInput && addCustomBtn && itemList && saveListBtn && clearListBtn) {
        const storageKey = 'shoppingList';
        const currentUserName = currentUser || 'Unknown';
        let shoppingList = JSON.parse(localStorage.getItem(storageKey)) || [];

        function saveShoppingList() {
            localStorage.setItem(storageKey, JSON.stringify(shoppingList));
        }

        function formatOrdinalDateTime(isoString) {
            const date = new Date(isoString);
            const day = date.getDate();
            const suffix = day % 10 === 1 && day !== 11 ? 'st' : day % 10 === 2 && day !== 12 ? 'nd' : day % 10 === 3 && day !== 13 ? 'rd' : 'th';
            const month = date.toLocaleString('en-GB', { month: 'short' });
            const time = date.toLocaleString('en-GB', {
                hour: '2-digit',
                minute: '2-digit',
                hour12: false
            });
            return `${day}${suffix} ${month} ${time}`;
        }

        function renderList() {
            itemList.innerHTML = '';

            const headerRow = document.createElement('div');
            headerRow.className = 'shopping-list-header';
            headerRow.innerHTML = `
                <div class="shopping-header-cell shopping-header-item">Item</div>
                <div class="shopping-header-cell">Added by</div>
                <div class="shopping-header-cell">When</div>
                <div class="shopping-header-cell shopping-header-qty">Qty</div>
                <div class="shopping-header-cell shopping-header-action"></div>
            `;
            itemList.appendChild(headerRow);

            shoppingList.forEach((itemObj, index) => {
                const li = document.createElement('li');
                li.className = 'shopping-list-row';

                const itemContent = document.createElement('div');
                itemContent.className = 'shopping-item-content';

                const itemName = document.createElement('div');
                itemName.className = 'shopping-item-name';
                itemName.textContent = itemObj.name;
                itemContent.appendChild(itemName);

                const addedByCell = document.createElement('div');
                addedByCell.className = 'shopping-meta-cell';
                addedByCell.textContent = itemObj.addedBy || 'Unknown';

                const addedAtCell = document.createElement('div');
                addedAtCell.className = 'shopping-meta-cell';
                addedAtCell.textContent = formatOrdinalDateTime(itemObj.datetime);

                const controls = document.createElement('div');
                controls.className = 'shopping-controls';

                const qtyInput = document.createElement('input');
                qtyInput.type = 'number';
                qtyInput.min = 1;
                qtyInput.value = itemObj.qty;
                qtyInput.className = 'shopping-qty-input';
                qtyInput.addEventListener('change', () => {
                    shoppingList[index].qty = parseInt(qtyInput.value) || 1;
                    saveShoppingList();
                });

                const removeBtn = document.createElement('button');
                removeBtn.className = 'shopping-remove-btn';
                removeBtn.type = 'button';
                removeBtn.setAttribute('aria-label', 'Remove item');
                removeBtn.title = 'Remove item';

                const removeIcon = document.createElement('span');
                removeIcon.className = 'shopping-remove-icon';
                removeIcon.innerHTML = `
                    <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">
                        <path d="M9 3h6a1 1 0 0 1 1 1v1h3a1 1 0 1 1 0 2h-1v11a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2V7H5a1 1 0 1 1 0-2h3V4a1 1 0 0 1 1-1zm1 3v10h2V6h-2zm4 0v10h2V6h-2z" />
                    </svg>
                `;
                removeBtn.appendChild(removeIcon);

                removeBtn.onclick = () => {
                    shoppingList.splice(index, 1);
                    renderList();
                    saveShoppingList();
                };

                controls.appendChild(qtyInput);
                controls.appendChild(removeBtn);

                li.appendChild(itemContent);
                li.appendChild(addedByCell);
                li.appendChild(addedAtCell);
                li.appendChild(controls);
                itemList.appendChild(li);
            });
        }

        function addItem(item) {
            if (item && !shoppingList.some(obj => obj.name === item)) {
                shoppingList.push({ name: item, qty: 1, addedBy: currentUserName, datetime: new Date().toISOString() });
                renderList();
                saveShoppingList();
            }
        }

        commonItemBtns.forEach(btn => {
            btn.addEventListener('click', () => {
                addItem(btn.dataset.item);
            });
        });

        addCustomBtn.addEventListener('click', () => {
            const item = customItemInput.value.trim();
            if (item) {
                addItem(item);
                customItemInput.value = '';
            }
        });

        saveListBtn.addEventListener('click', () => {
            saveShoppingList();
            alert('Shopping list saved!');
        });

        clearListBtn.addEventListener('click', () => {
            shoppingList = [];
            renderList();
            localStorage.removeItem(storageKey);
        });

        renderList(); // Load list on page load
    }

    // Tasks functionality (only if elements exist)
    const customTaskInput = document.getElementById('custom-task');
    const addTaskBtn = document.getElementById('add-task-btn');
    const assigneeSelect = document.getElementById('task-assignee');
    const activeTaskList = document.getElementById('active-task-list');
    const completedTaskList = document.getElementById('completed-task-list');

    if (customTaskInput && addTaskBtn && assigneeSelect && activeTaskList && completedTaskList) {
        const knownUsers = ['dad', 'mam', 'david', 'sam'];
        const currentUserName = currentUser || 'Unknown';
        let tasks = [];

        function formatDateTime(isoString) {
            const date = new Date(isoString);
            return date.toLocaleString();
        }

        let completedVisible = false;

        function updateCompletedToggle() {
            if (completedVisible) {
                completedTaskList.classList.remove('collapsed');
                if (toggleCompletedBtn) toggleCompletedBtn.textContent = 'Hide completed';
            } else {
                completedTaskList.classList.add('collapsed');
                if (toggleCompletedBtn) toggleCompletedBtn.textContent = 'Show completed';
            }
        }

        function renderTasks() {
            const active = tasks.filter(t => t.assignedTo === currentUserName && !t.completed);
            const completed = tasks.filter(t => t.assignedTo === currentUserName && t.completed);

            activeTaskList.innerHTML = '';
            active.forEach(task => {
                const li = document.createElement('li');
                li.style.display = 'flex';
                li.style.alignItems = 'center';
                li.style.marginBottom = '10px';

                const checkbox = document.createElement('input');
                checkbox.type = 'checkbox';
                checkbox.style.marginRight = '10px';
                checkbox.checked = false;
                checkbox.addEventListener('change', () => {
                    fetch(`/api/tasks/${task.id}`, {
                        method: 'PUT',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ completed: true, completedAt: new Date().toISOString() })
                    })
                    .then(r => r.json())
                    .then(() => loadTasks())
                    .catch(err => console.error('Error updating task:', err));
                });

                const label = document.createElement('span');
                label.textContent = `${task.description} (created by ${task.createdBy || 'Unknown'} at ${formatDateTime(task.createdAt)})`;
                label.style.flex = '1';

                const assignedLabel = document.createElement('span');
                assignedLabel.textContent = `(assigned to ${task.assignedTo})`;
                assignedLabel.style.marginLeft = '10px';
                assignedLabel.style.fontStyle = 'italic';
                assignedLabel.style.fontSize = '0.9em';

                li.appendChild(checkbox);
                li.appendChild(label);
                li.appendChild(assignedLabel);
                activeTaskList.appendChild(li);
            });

            completedTaskList.innerHTML = '';
            completed.forEach(task => {
                const li = document.createElement('li');
                li.style.display = 'flex';
                li.style.alignItems = 'center';
                li.style.marginBottom = '10px';

                const label = document.createElement('span');
                label.textContent = `${task.description} (created by ${task.createdBy || 'Unknown'} at ${formatDateTime(task.createdAt)})`;
                label.style.flex = '1';

                const assignedLabel = document.createElement('span');
                assignedLabel.textContent = `(assigned to ${task.assignedTo})`;
                assignedLabel.style.marginLeft = '10px';
                assignedLabel.style.fontStyle = 'italic';
                assignedLabel.style.fontSize = '0.9em';

                const undoBtn = document.createElement('button');
                undoBtn.textContent = 'Re-open';
                undoBtn.className = 'button';
                undoBtn.style.marginLeft = '16px';
                undoBtn.addEventListener('click', () => {
                    fetch(`/api/tasks/${task.id}`, {
                        method: 'PUT',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ completed: false, completedAt: null })
                    })
                    .then(r => r.json())
                    .then(() => loadTasks())
                    .catch(err => console.error('Error updating task:', err));
                });

                li.appendChild(label);
                li.appendChild(assignedLabel);
                li.appendChild(undoBtn);
                completedTaskList.appendChild(li);
            });

            updateCompletedToggle();
        }

        function loadTasks() {
            fetch('/api/tasks')
                .then(r => r.json())
                .then(data => {
                    tasks = data;
                    renderTasks();
                })
                .catch(err => console.error('Error loading tasks:', err));
        }

        function addTask(description, assignedTo) {
            const trimmed = description.trim();
            if (!trimmed || !assignedTo) return;
            fetch('/api/tasks', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    description: trimmed,
                    assignedTo,
                    createdBy: currentUserName
                })
            })
            .then(r => r.json())
            .then(() => loadTasks())
            .catch(err => console.error('Error creating task:', err));
        }

        // Populate assignee dropdown
        assigneeSelect.innerHTML = '';
        knownUsers.forEach(user => {
            const option = document.createElement('option');
            option.value = user;
            option.textContent = user;
            if (user === currentUserName) {
                option.selected = true;
            }
            assigneeSelect.appendChild(option);
        });

        const toggleCompletedBtn = document.getElementById('toggle-completed-btn');

        const assignedTaskBtns = document.querySelectorAll('.task-assigned-btn');
        if (assignedTaskBtns.length > 0) {
            assignedTaskBtns.forEach(btn => {
                btn.addEventListener('click', () => {
                    const task = btn.dataset.task;
                    const assignee = btn.dataset.assignee;
                    addTask(task, assignee);
                    alert('Done!');
                });
            });
        }

        if (toggleCompletedBtn) {
            toggleCompletedBtn.addEventListener('click', () => {
                completedVisible = !completedVisible;
                updateCompletedToggle();
            });
        }

        addTaskBtn.addEventListener('click', () => {
            const task = customTaskInput.value.trim();
            const assignee = assigneeSelect.value || currentUserName;
            if (task) {
                addTask(task, assignee);
                customTaskInput.value = '';
                alert('Done!');
            }
        });

        loadTasks();
    }

    // Messages functionality (only if elements exist)
    const recipientSelect = document.getElementById('message-recipient');
    const messageText = document.getElementById('message-text');
    const sendMessageBtn = document.getElementById('send-message-btn');
    const inboxList = document.getElementById('inbox-list');
    const sentList = document.getElementById('sent-list');
    const messageTabs = document.querySelectorAll('.message-tab');

    if (recipientSelect && messageText && sendMessageBtn && inboxList && sentList) {
        const messageStorageKey = 'messages';
        const knownUsers = ['dad', 'mam', 'david', 'sam'];
        const currentUserName = currentUser || 'Unknown';
        let messages = JSON.parse(localStorage.getItem(messageStorageKey)) || [];
        let activeMessageTab = 'inbox';

        function saveMessages() {
            localStorage.setItem(messageStorageKey, JSON.stringify(messages));
        }

        function formatDateTime(isoString) {
            const date = new Date(isoString);
            return date.toLocaleString();
        }

        function setActiveMessageTab(tabName) {
            activeMessageTab = tabName;
            messageTabs.forEach(tab => {
                const isActive = tab.dataset.tab === tabName;
                tab.classList.toggle('active', isActive);
            });

            inboxList.classList.toggle('active-list', tabName === 'inbox');
            sentList.classList.toggle('active-list', tabName === 'sent');
        }

        function createMessageItem(msg, mode) {
            const li = document.createElement('li');

            const header = document.createElement('div');
            header.className = 'message-list-header';

            const sender = document.createElement('strong');
            sender.textContent = mode === 'inbox' ? `From ${msg.from}` : `To ${msg.to}`;

            const when = document.createElement('span');
            when.className = 'message-list-meta';
            when.textContent = formatDateTime(msg.sentAt);

            header.appendChild(sender);
            header.appendChild(when);

            const body = document.createElement('p');
            body.className = 'message-list-body';
            body.textContent = msg.body;

            const actions = document.createElement('div');
            actions.className = 'message-list-actions';

            const replyBtn = document.createElement('button');
            replyBtn.type = 'button';
            replyBtn.className = 'button';
            replyBtn.textContent = 'Reply';
            replyBtn.addEventListener('click', () => {
                recipientSelect.value = mode === 'inbox' ? msg.from : msg.to;
                messageText.value = `\n\nRe: ${msg.body}`;
                messageText.focus();
                setActiveMessageTab('inbox');
            });

            const deleteBtn = document.createElement('button');
            deleteBtn.type = 'button';
            deleteBtn.className = 'button danger-btn';
            deleteBtn.textContent = 'Delete';
            deleteBtn.addEventListener('click', () => {
                messages = messages.filter(m => m.id !== msg.id);
                saveMessages();
                renderMessages();
                alert('Message deleted.');
            });

            actions.appendChild(replyBtn);
            actions.appendChild(deleteBtn);

            li.appendChild(header);
            li.appendChild(body);
            li.appendChild(actions);
            return li;
        }

        function renderMessages() {
            const inbox = messages.filter(m => m.to === currentUserName);
            const sent = messages.filter(m => m.from === currentUserName);

            inbox.sort((a, b) => new Date(b.sentAt) - new Date(a.sentAt));
            sent.sort((a, b) => new Date(b.sentAt) - new Date(a.sentAt));

            inboxList.innerHTML = '';
            sentList.innerHTML = '';

            inbox.forEach(msg => inboxList.appendChild(createMessageItem(msg, 'inbox')));
            sent.forEach(msg => sentList.appendChild(createMessageItem(msg, 'sent')));

            if (!inboxList.querySelector('li')) {
                const empty = document.createElement('li');
                empty.textContent = 'No messages yet.';
                inboxList.appendChild(empty);
            }

            if (!sentList.querySelector('li')) {
                const empty = document.createElement('li');
                empty.textContent = 'No sent messages yet.';
                sentList.appendChild(empty);
            }

            setActiveMessageTab(activeMessageTab);
        }

        recipientSelect.innerHTML = '';
        knownUsers.forEach(user => {
            if (user === currentUserName) return;
            const option = document.createElement('option');
            option.value = user;
            option.textContent = user;
            recipientSelect.appendChild(option);
        });
        const option = document.createElement('option');
        option.value = "Everyone";
        option.textContent = "Everyone";
        recipientSelect.appendChild(option);

        

        sendMessageBtn.addEventListener('click', () => {
            const recipient = recipientSelect.value;
            const body = messageText.value.trim();
            if (!recipient || !body) return;

            if (recipient == "Everyone")
            {
                knownUsers.forEach(user => {
                    messages.push({
                    id: `${Date.now()}_${Math.random().toString(16).slice(2)}`,
                    from: currentUserName,
                    to: user,
                    body,
                    sentAt: new Date().toISOString()
                    });
                })
            }

            messages.push({
                id: `${Date.now()}_${Math.random().toString(16).slice(2)}`,
                from: currentUserName,
                to: recipient,
                body,
                sentAt: new Date().toISOString()
            });
            saveMessages();
            messageText.value = '';
            renderMessages();
            alert('Message sent!');
        });

        messageTabs.forEach(tab => {
            tab.addEventListener('click', () => setActiveMessageTab(tab.dataset.tab));
        });

        renderMessages();
    }
});


function sendMessageToBackend(message) {
    fetch('/api/send_message', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify({ message: message })
    })
    .then(response => response.json())
    .then(data => {
        updateFamilyList(data.family);
    })
    .catch(error => console.error('Error:', error));
}

function updateFamilyList(family) {
    familyList.innerHTML = '';
    family.forEach(member => {
        const li = document.createElement('li');
        li.textContent = member;
        familyList.appendChild(li);
    });
}
