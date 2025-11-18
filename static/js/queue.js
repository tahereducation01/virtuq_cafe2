// Enhanced queue management with real-time updates

let currentTokenId = null;

document.addEventListener('DOMContentLoaded', function() {
    // Initialize based on current page
    if (document.getElementById('liveQueue')) {
        initializeQueueUpdates();
    }
    
    if (document.getElementById('positionMarker')) {
        initializePositionTracking();
    }
});

function initializeQueueUpdates() {
    // Update immediately
    updateLiveQueue();
    
    // Update every 5 seconds
    setInterval(updateLiveQueue, 5000);
}

function initializePositionTracking() {
    updatePositionVisualization();
    setInterval(updatePositionVisualization, 10000);
}

function updateLiveQueue() {
    fetch('/get_queue_updates')
        .then(response => {
            if (!response.ok) throw new Error('Network response was not ok');
            return response.json();
        })
        .then(data => {
            if (data.live_queue) {
                updateQueueDisplay(data.live_queue);
            }
        })
        .catch(error => {
            console.error('Error updating queue:', error);
            showQueueError('Failed to update queue. Please refresh the page.');
        });
}

function updateQueueDisplay(queueData) {
    const queueContainer = document.getElementById('liveQueue');
    if (!queueContainer) return;

    // Clear existing content but preserve any notifications
    const existingNotifications = queueContainer.querySelectorAll('.update-notification');
    queueContainer.innerHTML = '';
    
    // Re-add notifications
    existingNotifications.forEach(notification => {
        queueContainer.appendChild(notification);
    });

    if (queueData.length === 0) {
        const emptyMessage = document.createElement('div');
        emptyMessage.className = 'empty-queue-message';
        emptyMessage.innerHTML = `
            <i class="fas fa-users-slash"></i>
            <p>No customers in queue</p>
        `;
        queueContainer.appendChild(emptyMessage);
        return;
    }

    queueData.forEach((token, index) => {
        const queueItem = document.createElement('div');
        queueItem.className = `queue-item fade-in ${index === 0 ? 'next-to-serve' : ''}`;
        queueItem.innerHTML = `
            <div class="queue-item-main">
                <span class="token-badge ${index === 0 ? 'pulse' : ''}">${token.token_number}</span>
                <div class="queue-item-info">
                    <span class="service-name">${token.service_name}</span>
                    <span class="user-name">${token.user_name}</span>
                </div>
                <div class="queue-position-badge">
                    #${index + 1}
                </div>
            </div>
            ${index === 0 ? '<div class="next-indicator">Next to serve</div>' : ''}
        `;
        
        // Add click handler for admin functionality
        if (window.location.pathname.includes('admin')) {
            queueItem.style.cursor = 'pointer';
            queueItem.addEventListener('click', () => serveToken(token.id));
        }
        
        queueContainer.appendChild(queueItem);
    });
}

function updatePositionVisualization() {
    const positionMarker = document.getElementById('positionMarker');
    if (!positionMarker) return;

    const positionText = document.querySelector('.stat-number:first-child');
    const waitTimeText = document.querySelector('.stat-number:last-child');
    
    // Simulate position updates - in real app, this would come from the server
    const currentPosition = parseInt('{{ active_token.position if active_token else 0 }}');
    const estimatedWait = parseInt('{{ active_token.estimated_wait_time if active_token else 0 }}');
    
    if (currentPosition > 0) {
        // Calculate progress (inverse since 0 position means you're next)
        const progress = Math.max(0, 100 - (currentPosition * 20));
        positionMarker.style.left = progress + '%';
        
        // Update stats with animation
        animateCounter(positionText, currentPosition);
        animateCounter(waitTimeText, estimatedWait);
    } else if (currentPosition === 0 && active_token) {
        // You're next!
        positionMarker.style.left = '95%';
        positionMarker.querySelector('.position-label').textContent = 'You\'re next!';
        positionMarker.querySelector('.position-marker').style.background = 'var(--success)';
    }
}

function animateCounter(element, targetValue) {
    if (!element) return;
    
    const current = parseInt(element.textContent) || 0;
    const difference = targetValue - current;
    const duration = 1000;
    const steps = 20;
    const stepSize = difference / steps;
    let currentStep = 0;
    
    const timer = setInterval(() => {
        currentStep++;
        const newValue = Math.round(current + (stepSize * currentStep));
        element.textContent = newValue;
        
        if (currentStep >= steps) {
            element.textContent = targetValue;
            clearInterval(timer);
        }
    }, duration / steps);
}

function refreshQueue(event) {
    const btn = event?.target?.closest('button') || document.getElementById('refreshBtn');
    if (!btn) return;
    
    const originalHtml = btn.innerHTML;
    
    btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Refreshing...';
    btn.disabled = true;
    
    // Force update
    updateLiveQueue();
    updatePositionVisualization();
    
    setTimeout(() => {
        btn.innerHTML = originalHtml;
        btn.disabled = false;
        
        // Show success message
        showQueueNotification('Queue updated successfully!', 'success');
    }, 1000);
}

function showQueueNotification(message, type = 'info') {
    const queueContainer = document.getElementById('liveQueue');
    if (!queueContainer) return;
    
    const notification = document.createElement('div');
    notification.className = `update-notification slide-in ${type}`;
    notification.innerHTML = `
        <i class="fas fa-${getNotificationIcon(type)}"></i>
        ${message}
    `;
    
    queueContainer.prepend(notification);
    
    setTimeout(() => {
        notification.classList.add('fade-out');
        setTimeout(() => {
            if (notification.parentElement) {
                notification.remove();
            }
        }, 500);
    }, 3000);
}

function showQueueError(message) {
    showQueueNotification(message, 'error');
}

function getNotificationIcon(type) {
    const icons = {
        'success': 'check-circle',
        'error': 'exclamation-circle',
        'info': 'info-circle',
        'warning': 'exclamation-triangle'
    };
    return icons[type] || 'info-circle';
}

// Admin functions
function serveToken(tokenId) {
    if (!confirm('Mark this token as served?')) return;
    
    fetch(`/serve_token/${tokenId}`)
        .then(response => {
            if (response.ok) {
                showQueueNotification('Token marked as served!', 'success');
                // Refresh queue after a short delay
                setTimeout(updateLiveQueue, 1000);
            } else {
                throw new Error('Failed to serve token');
            }
        })
        .catch(error => {
            console.error('Error serving token:', error);
            showQueueNotification('Failed to serve token', 'error');
        });
}

// Auto-refresh when page becomes visible
document.addEventListener('visibilitychange', function() {
    if (!document.hidden) {
        updateLiveQueue();
        updatePositionVisualization();
    }
});