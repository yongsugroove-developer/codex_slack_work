(function ($) {
    "use strict";

    function setActionMessage(message) {
        $("#action-message").text(message || "");
    }

    function renderConnection(connection) {
        const badge = $("#connection-badge");
        badge
            .text(connection.connected ? "연결됨" : "미연결")
            .removeClass("warning success")
            .addClass(connection.connected ? "success" : "warning");
        $("#connection-message").text(connection.message);
    }

    function renderBrief(brief) {
        if (!brief) {
            $("#brief-summary").text("브리핑이 아직 생성되지 않았습니다.");
            $("#brief-meta").text("Google Calendar 연결 후 새로고침을 실행해주세요.");
            return;
        }

        $("#brief-summary").text(brief.summary_text);
        $("#brief-meta").text(
            "미션 레벨 " +
            brief.mission_level +
            " · 중요 일정 " +
            brief.important_event_count +
            "건 / 전체 일정 " +
            brief.total_event_count +
            "건"
        );
    }

    function renderEvents(events, scoreThreshold) {
        const list = $("#events-list");
        const empty = $("#events-empty");
        $("#event-count").text(events.length + "건");
        list.empty();

        if (!events.length) {
            empty.show();
            return;
        }

        empty.hide();
        events.forEach(function (event) {
            const isImportant = event.score >= scoreThreshold;
            const reasons = event.reasons.length ? event.reasons.join(" / ") : "규칙에 따라 일반 일정으로 분류";
            const item = [
                '<article class="event-item ' + (isImportant ? "important" : "") + '">',
                "<h4>" + escapeHtml(event.title) + "</h4>",
                '<div class="event-meta">',
                "<span>" + formatTime(event.start_at) + " - " + formatTime(event.end_at) + "</span>",
                "<span>점수 " + event.score + "</span>",
                "<span>" + escapeHtml(event.location || "장소 없음") + "</span>",
                "<span>참석자 " + event.attendees_count + "명</span>",
                "</div>",
                "<p class='muted'>" + escapeHtml(reasons) + "</p>",
                "</article>",
            ].join("");
            list.append(item);
        });
    }

    function renderForms(data) {
        $("#timezone-value").text(data.timezone);
        $("#notification-time-value").text(data.notification.morning_notification_time);
        $("#keywords").val(data.rules.keywords.join(", "));
        $("#attendee-threshold").val(data.rules.attendee_threshold);
        $("#score-threshold").val(data.rules.score_threshold);
        $("#early-hour").val(data.rules.early_hour);
        $("#morning-time").val(data.notification.morning_notification_time);
        $("#summary-limit").val(data.notification.summary_limit);
    }

    function loadDashboard() {
        $.getJSON("/api/dashboard")
            .done(function (data) {
                renderConnection(data.connection);
                renderBrief(data.brief);
                renderForms(data);
                renderEvents(data.events, data.rules.score_threshold);
            })
            .fail(function (xhr) {
                const message = xhr.responseJSON && xhr.responseJSON.detail ? xhr.responseJSON.detail : "대시보드 로딩에 실패했습니다.";
                setActionMessage(message);
            });
    }

    function escapeHtml(value) {
        return String(value)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#39;");
    }

    function formatTime(value) {
        const date = new Date(value);
        return date.toLocaleTimeString("ko-KR", { hour: "2-digit", minute: "2-digit", hour12: false });
    }

    $("#rule-form").on("submit", function (event) {
        event.preventDefault();
        const payload = {
            keywords: $("#keywords").val().split(",").map(function (item) { return item.trim(); }).filter(Boolean),
            attendee_threshold: Number($("#attendee-threshold").val()),
            score_threshold: Number($("#score-threshold").val()),
            early_hour: Number($("#early-hour").val()),
        };

        $.ajax({
            url: "/api/settings/rules",
            method: "PUT",
            contentType: "application/json",
            data: JSON.stringify(payload),
        }).done(function () {
            setActionMessage("중요도 규칙을 저장했습니다.");
            loadDashboard();
        }).fail(function () {
            setActionMessage("중요도 규칙 저장에 실패했습니다.");
        });
    });

    $("#notification-form").on("submit", function (event) {
        event.preventDefault();
        const payload = {
            morning_notification_time: $("#morning-time").val(),
            summary_limit: Number($("#summary-limit").val()),
        };

        $.ajax({
            url: "/api/settings/notification",
            method: "PUT",
            contentType: "application/json",
            data: JSON.stringify(payload),
        }).done(function () {
            setActionMessage("알림 설정을 저장했습니다.");
            loadDashboard();
        }).fail(function () {
            setActionMessage("알림 설정 저장에 실패했습니다.");
        });
    });

    $("#device-form").on("submit", function (event) {
        event.preventDefault();
        const payload = {
            token: $("#device-token").val().trim(),
            platform: "android",
        };

        $.ajax({
            url: "/api/devices/register",
            method: "POST",
            contentType: "application/json",
            data: JSON.stringify(payload),
        }).done(function (data) {
            setActionMessage(data.message + " 활성 디바이스 " + data.activeDeviceCount + "개");
            $("#device-token").val("");
        }).fail(function () {
            setActionMessage("디바이스 토큰 등록에 실패했습니다.");
        });
    });

    $("#refresh-brief-button").on("click", function () {
        $.post("/api/actions/refresh")
            .done(function (data) {
                setActionMessage(
                    "일정 " + data.fetched_count + "건 동기화, 중요 일정 " + data.important_count + "건. " + data.message
                );
                loadDashboard();
            })
            .fail(function (xhr) {
                const message = xhr.responseJSON && xhr.responseJSON.detail ? xhr.responseJSON.detail : "브리핑 새로고침에 실패했습니다.";
                setActionMessage(message);
            });
    });

    $(loadDashboard);
})(jQuery);
