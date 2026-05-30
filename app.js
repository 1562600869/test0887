const API_BASE = '';

function formatMoney(fen) {
    return '¥' + (fen / 100).toFixed(2);
}

function parseMoney(yuan) {
    return Math.round(parseFloat(yuan) * 100);
}

async function api(url, options = {}) {
    const response = await fetch(API_BASE + url, {
        headers: {
            'Content-Type': 'application/json',
            ...options.headers
        },
        ...options
    });
    const data = await response.json();
    if (!response.ok) {
        throw new Error(data.error || '请求失败');
    }
    return data;
}

function initTabs() {
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const tabId = btn.dataset.tab;
            document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
            document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
            btn.classList.add('active');
            document.getElementById(tabId).classList.add('active');
            
            if (tabId === 'rentals') loadRentals();
            if (tabId === 'active') loadActiveRentals();
        });
    });
}

async function loadEquipment() {
    try {
        const equipments = await api('/api/equipment');
        const tbody = document.getElementById('equipment-list');
        
        if (equipments.length === 0) {
            tbody.innerHTML = `<tr><td colspan="7" class="empty-state">暂无装备数据</td></tr>`;
            return;
        }
        
        tbody.innerHTML = equipments.map(e => `
            <tr>
                <td>${e.id}</td>
                <td><strong>${e.name}</strong></td>
                <td><span class="category-badge">${e.category}</span></td>
                <td>${e.spec || '-'}</td>
                <td>${formatMoney(e.purchase_price)}</td>
                <td><span class="status-badge status-${e.status}">${e.status}</span></td>
                <td>
                    <button class="btn btn-sm btn-primary" onclick="editEquipment(${e.id})">编辑</button>
                    <button class="btn btn-sm btn-secondary" onclick="showHistory(${e.id}, '${e.name}')">历史</button>
                    <button class="btn btn-sm btn-danger" onclick="deleteEquipment(${e.id})">删除</button>
                </td>
            </tr>
        `).join('');
    } catch (err) {
        alert('加载装备列表失败: ' + err.message);
    }
}

function showEquipmentModal(equipment = null) {
    const modal = document.getElementById('equipment-modal');
    const title = document.getElementById('equipment-modal-title');
    
    if (equipment) {
        title.textContent = '编辑装备';
        document.getElementById('equipment-id').value = equipment.id;
        document.getElementById('equipment-name').value = equipment.name;
        document.getElementById('equipment-category').value = equipment.category;
        document.getElementById('equipment-spec').value = equipment.spec || '';
        document.getElementById('equipment-price').value = (equipment.purchase_price / 100).toFixed(2);
        document.getElementById('equipment-status').value = equipment.status;
    } else {
        title.textContent = '添加装备';
        document.getElementById('equipment-id').value = '';
        document.getElementById('equipment-form').reset();
    }
    
    modal.classList.add('active');
}

function closeEquipmentModal() {
    document.getElementById('equipment-modal').classList.remove('active');
}

async function editEquipment(id) {
    try {
        const equipment = await api(`/api/equipment/${id}`);
        showEquipmentModal(equipment);
    } catch (err) {
        alert('获取装备信息失败: ' + err.message);
    }
}

async function saveEquipment(event) {
    event.preventDefault();
    
    const id = document.getElementById('equipment-id').value;
    const data = {
        name: document.getElementById('equipment-name').value,
        category: document.getElementById('equipment-category').value,
        spec: document.getElementById('equipment-spec').value,
        purchase_price: parseMoney(document.getElementById('equipment-price').value),
        status: document.getElementById('equipment-status').value
    };
    
    try {
        if (id) {
            await api(`/api/equipment/${id}`, {
                method: 'PUT',
                body: JSON.stringify(data)
            });
        } else {
            await api('/api/equipment', {
                method: 'POST',
                body: JSON.stringify(data)
            });
        }
        closeEquipmentModal();
        loadEquipment();
    } catch (err) {
        alert('保存失败: ' + err.message);
    }
}

async function deleteEquipment(id) {
    if (!confirm('确定要删除这个装备吗？')) return;
    
    try {
        await api(`/api/equipment/${id}`, { method: 'DELETE' });
        loadEquipment();
    } catch (err) {
        alert('删除失败: ' + err.message);
    }
}

async function loadRentals() {
    try {
        const rentals = await api('/api/rentals');
        const tbody = document.getElementById('rentals-list');
        
        if (rentals.length === 0) {
            tbody.innerHTML = `<tr><td colspan="9" class="empty-state">暂无租借记录</td></tr>`;
            return;
        }
        
        tbody.innerHTML = rentals.map(r => {
            const status = r.returned ? '已归还' : '租借中';
            const statusClass = r.returned ? '已归还' : '租借中';
            return `
                <tr class="${r.is_overdue ? 'overdue' : ''}">
                    <td>${r.id}</td>
                    <td>${r.renter_name}</td>
                    <td>${r.renter_phone}</td>
                    <td>${r.equipment_name} <span class="category-badge">${r.category}</span></td>
                    <td>${r.rental_date}</td>
                    <td>${r.return_date || '-'}</td>
                    <td>${formatMoney(r.daily_rate)}</td>
                    <td>
                        ${r.is_overdue ? 
                            `<span class="status-badge overdue-badge">超期</span>` :
                            `<span class="status-badge status-${statusClass}">${status}</span>`
                        }
                    </td>
                    <td>
                        ${!r.returned ? 
                            `<button class="btn btn-sm btn-success" onclick="showReturnModal(${r.id})">归还</button>` :
                            `<span class="status-badge status-已归还">${r.status_after || '-'}</span>`
                        }
                    </td>
                </tr>
            `;
        }).join('');
    } catch (err) {
        alert('加载租借记录失败: ' + err.message);
    }
}

async function loadActiveRentals() {
    try {
        const rentals = await api('/api/rentals/active');
        const tbody = document.getElementById('active-list');
        
        document.getElementById('active-count').textContent = rentals.length;
        document.getElementById('overdue-count').textContent = rentals.filter(r => r.is_overdue).length;
        
        if (rentals.length === 0) {
            tbody.innerHTML = `<tr><td colspan="9" class="empty-state">当前没有租借中的装备</td></tr>`;
            return;
        }
        
        tbody.innerHTML = rentals.map(r => `
            <tr class="${r.is_overdue ? 'overdue' : ''}">
                <td>${r.id}</td>
                <td>${r.renter_name}</td>
                <td>${r.renter_phone}</td>
                <td>${r.equipment_name} <span class="category-badge">${r.category}</span></td>
                <td>${r.rental_date}</td>
                <td>${r.return_date || '-'}</td>
                <td>${formatMoney(r.daily_rate)}</td>
                <td>
                    ${r.is_overdue ? 
                        `<span class="status-badge overdue-badge">超期未还</span>` :
                        `<span class="status-badge status-租借中">租借中</span>`
                    }
                </td>
                <td>
                    <button class="btn btn-sm btn-success" onclick="showReturnModal(${r.id})">归还</button>
                </td>
            </tr>
        `).join('');
    } catch (err) {
        alert('加载当前租借失败: ' + err.message);
    }
}

async function loadAvailableEquipment() {
    try {
        const equipments = await api('/api/equipment');
        const rentals = await api('/api/rentals/active');
        const activeIds = new Set(rentals.map(r => r.equipment_id));
        
        const available = equipments.filter(e => 
            !activeIds.has(e.id) && (e.status === '良好' || e.status === '轻微损耗')
        );
        
        const select = document.getElementById('rental-equipment');
        select.innerHTML = '<option value="">请选择装备</option>' + 
            available.map(e => 
                `<option value="${e.id}">${e.name} - ${e.category} (${e.status})</option>`
            ).join('');
        
        return available.length > 0;
    } catch (err) {
        return false;
    }
}

function showRentalModal() {
    loadAvailableEquipment();
    document.getElementById('rental-form').reset();
    document.getElementById('rental-date').valueAsDate = new Date();
    document.getElementById('rental-modal').classList.add('active');
}

function closeRentalModal() {
    document.getElementById('rental-modal').classList.remove('active');
}

async function saveRental(event) {
    event.preventDefault();
    
    const data = {
        equipment_id: parseInt(document.getElementById('rental-equipment').value),
        renter_name: document.getElementById('renter-name').value,
        renter_phone: document.getElementById('renter-phone').value,
        rental_date: document.getElementById('rental-date').value,
        return_date: document.getElementById('return-date').value || null,
        daily_rate: parseMoney(document.getElementById('daily-rate').value)
    };
    
    try {
        await api('/api/rentals', {
            method: 'POST',
            body: JSON.stringify(data)
        });
        closeRentalModal();
        loadRentals();
        loadActiveRentals();
    } catch (err) {
        alert('创建租借失败: ' + err.message);
    }
}

function showReturnModal(rentalId) {
    document.getElementById('return-rental-id').value = rentalId;
    document.getElementById('actual-return-date').valueAsDate = new Date();
    document.getElementById('return-modal').classList.add('active');
}

function closeReturnModal() {
    document.getElementById('return-modal').classList.remove('active');
}

async function returnEquipment(event) {
    event.preventDefault();
    
    const rentalId = document.getElementById('return-rental-id').value;
    const data = {
        status_after: document.getElementById('return-status').value,
        return_date: document.getElementById('actual-return-date').value
    };
    
    try {
        await api(`/api/rentals/${rentalId}/return`, {
            method: 'PUT',
            body: JSON.stringify(data)
        });
        closeReturnModal();
        loadRentals();
        loadActiveRentals();
        loadEquipment();
    } catch (err) {
        alert('归还失败: ' + err.message);
    }
}

async function showHistory(equipId, equipName) {
    try {
        const data = await api(`/api/equipment/${equipId}/history`);
        
        document.getElementById('history-title').textContent = `${equipName} - 租借历史`;
        document.getElementById('total-income').textContent = formatMoney(data.total_income || 0);
        
        const tbody = document.getElementById('history-list');
        
        if (data.rentals.length === 0) {
            tbody.innerHTML = `<tr><td colspan="8" class="empty-state">暂无租借历史</td></tr>`;
        } else {
            tbody.innerHTML = data.rentals.map(r => {
                let days = 0;
                if (r.returned && r.return_date) {
                    const start = new Date(r.rental_date);
                    const end = new Date(r.return_date);
                    days = Math.max(0, Math.ceil((end - start) / (1000 * 60 * 60 * 24)));
                }
                const total = days * r.daily_rate;
                
                return `
                    <tr>
                        <td>${r.renter_name}</td>
                        <td>${r.renter_phone}</td>
                        <td>${r.rental_date}</td>
                        <td>${r.return_date || '-'}</td>
                        <td><span class="status-badge status-${r.status_before}">${r.status_before}</span></td>
                        <td>${r.status_after ? `<span class="status-badge status-${r.status_after}">${r.status_after}</span>` : '-'}</td>
                        <td>${formatMoney(r.daily_rate)}</td>
                        <td>${r.returned ? formatMoney(total) : '-'}</td>
                    </tr>
                `;
            }).join('');
        }
        
        document.getElementById('history-modal').classList.add('active');
    } catch (err) {
        alert('加载历史记录失败: ' + err.message);
    }
}

function closeHistoryModal() {
    document.getElementById('history-modal').classList.remove('active');
}

window.onclick = function(event) {
    if (event.target.classList.contains('modal')) {
        event.target.classList.remove('active');
    }
};

document.addEventListener('DOMContentLoaded', () => {
    initTabs();
    loadEquipment();
});
