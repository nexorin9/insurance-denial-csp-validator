/**
 * 医保拒付规则CSP验证器 - 前端JavaScript
 */

(function() {
    'use strict';

    // API基础URL
    const API_BASE = '';

    /**
     * 通用API请求
     */
    async function apiRequest(endpoint, options = {}) {
        const url = API_BASE + endpoint;
        const config = {
            headers: {
                'Content-Type': 'application/json',
                ...options.headers
            },
            ...options
        };

        try {
            const response = await fetch(url, config);
            const data = await response.json();
            return data;
        } catch (error) {
            console.error('API请求失败:', error);
            throw error;
        }
    }

    /**
     * 格式化日期
     */
    function formatDate(dateString) {
        if (!dateString) return '-';
        const date = new Date(dateString);
        return date.toLocaleDateString('zh-CN');
    }

    /**
     * 格式化金额
     */
    function formatCurrency(amount) {
        return '¥' + parseFloat(amount).toFixed(2);
    }

    /**
     * CSV导出功能
     */
    window.exportToCsv = function(data, filename, headers) {
        if (!data || data.length === 0) {
            alert('没有数据可导出');
            return;
        }

        // 添加BOM以支持Excel中文
        let csv = '\ufeff';

        // 添加表头
        csv += headers.join(',') + '\n';

        // 添加数据行
        data.forEach(row => {
            const values = headers.map(header => {
                const key = header.toLowerCase();
                let value = row[key] || row[header] || '';
                // 转义引号并包装
                value = String(value).replace(/"/g, '""');
                return '"' + value + '"';
            });
            csv += values.join(',') + '\n';
        });

        // 创建Blob并下载
        const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' });
        const url = URL.createObjectURL(blob);
        const link = document.createElement('a');
        link.href = url;
        link.download = filename;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        URL.revokeObjectURL(url);
    };

    /**
     * 验证文件类型
     */
    window.isValidFileType = function(filename, allowedTypes) {
        const ext = filename.split('.').pop().toLowerCase();
        return allowedTypes.includes(ext);
    };

    /**
     * 显示加载状态
     */
    window.showLoading = function(element, message) {
        element.innerHTML = `<div class="loading">${message || '加载中...'}</div>`;
        element.classList.add('loading');
    };

    /**
     * 隐藏加载状态
     */
    window.hideLoading = function(element) {
        element.classList.remove('loading');
    };

    // 导出到全局
    window.InsuranceValidator = {
        apiRequest,
        formatDate,
        formatCurrency,
        exportToCsv,
        isValidFileType,
        showLoading,
        hideLoading
    };

})();