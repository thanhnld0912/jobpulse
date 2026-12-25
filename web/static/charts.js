// Biểu đồ đường tỉ trọng theo tuần. Mỗi <canvas data-role> là một nghề; số liệu nằm trong <script id="series">.
(() => {
  const el = document.getElementById('series');
  if (!el || typeof Chart === 'undefined') return;
  const data = JSON.parse(el.textContent);
  const day = d => d.slice(8, 10) + '/' + d.slice(5, 7);
  const pct = v => v.toLocaleString('vi-VN', {maximumFractionDigits: 1}) + '%';
  Chart.defaults.font.family = 'Inter, sans-serif';
  Chart.defaults.color = '#4a535b';
  document.querySelectorAll('canvas[data-role]').forEach(canvas => {
    const row = data.roles[canvas.dataset.role];
    new Chart(canvas, {
      type: 'line',
      data: {labels: data.periods.map(day), datasets: [{data: row.share.map(v => v * 100), borderColor: '#257de0',
        backgroundColor: '#257de01f', fill: true, borderWidth: 2, pointRadius: data.periods.length < 8 ? 4 : 0,
        pointHoverRadius: 5, tension: 0}]},
      options: {
        maintainAspectRatio: false, animation: false, interaction: {mode: 'index', intersect: false},
        plugins: {legend: {display: false}, tooltip: {displayColors: false, callbacks: {
          title: items => 'Tuần từ ' + items[0].label,
          label: c => `${pct(c.parsed.y)} số tin (${row.jobs[c.dataIndex].toLocaleString('vi-VN')} tin)`}}},
        scales: {x: {grid: {display: false}, ticks: {maxTicksLimit: 5, maxRotation: 0}},
          y: {beginAtZero: true, border: {display: false}, grid: {color: '#e3e7ea'},
            ticks: {maxTicksLimit: 4, callback: v => v + '%'}}}
      }
    });
  });
})();
