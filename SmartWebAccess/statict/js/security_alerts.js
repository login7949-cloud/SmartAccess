$(document).ready(function () {

    let currentPage = 1;
    let totalPages = 1;
    let searchTimer;
    let activeRequest = null;


    // ==========================================
    // FORMAT TEXT
    // ==========================================

    function formatText(value) {

        return String(value || "-")
            .replace(/_/g, " ");

    }


    // ==========================================
    // FORMAT UTC TIMESTAMP
    // ==========================================

    function formatUtcTimestamp(value) {

        if (!value) {

            return "-";

        }

        const date = new Date(

            value.replace(" ", "T") + "Z"

        );

        if (isNaN(date.getTime())) {

            return value;

        }

        return date.toLocaleString("en-GB");

    }


    // ==========================================
    // CREATE TABLE CELL
    // ==========================================

    function createCell(value) {

        return $("<td>").text(

            value === null ||
            value === undefined ||
            value === ""

                ? "-"

                : value

        );

    }


    // ==========================================
    // CREATE STATUS BADGE
    // ==========================================

    function createBadge(value) {

        const status = String(value || "");

        const badge = $("<span>")

            .addClass("activity-badge")

            .addClass(status.toLowerCase())

            .text(formatText(status));

        return $("<td>").append(badge);

    }


    // ==========================================
    // EMPTY TABLE MESSAGE
    // ==========================================

    function showMessage(table, columns, message) {

        $(table).empty();

        $("<tr>")

            .append(

                $("<td>")

                    .attr("colspan", columns)

                    .addClass("empty-state")

                    .text(message)

            )

            .appendTo(table);

    }


    // ==========================================
    // LOAD SECURITY STATISTICS
    // ==========================================

    function loadStatistics() {

        $.getJSON("/api/security-statistics")

            .done(function (data) {

                $("#totalAlerts").text(
                    data.total
                );

                $("#highAlerts").text(
                    data.high
                );

                $("#criticalAlerts").text(
                    data.critical
                );

                $("#suspendedDevices").text(
                    data.suspended
                );

                $("#totalViolations").text(
                    data.violations
                );

            })

            .fail(function () {

                console.error(
                    "Failed to load security statistics."
                );

            });

    }


    // ==========================================
    // LOAD DEVICE FILTER
    // ==========================================

    function loadDevices() {

        $.getJSON("/api/activity-devices")

            .done(function (devices) {

                const selected = $("#deviceFilter").val();

                $("#deviceFilter").empty();

                $("<option>")

                    .val("")

                    .text("All Devices")

                    .appendTo("#deviceFilter");

                $.each(devices, function (index, device) {

                    $("<option>")

                        .val(device.id)

                        .text(

                            device.device_name +

                            " (" +

                            (device.ip_address || "-") +

                            ")"

                        )

                        .appendTo("#deviceFilter");

                });

                $("#deviceFilter").val(selected || "");

            })

            .fail(function () {

                console.error(
                    "Failed to load devices."
                );

            });

    }


    // ==========================================
    // LOAD SECURITY ALERTS
    // ==========================================

    function loadAlerts() {

        if (activeRequest) {

            activeRequest.abort();

        }

        activeRequest = $.ajax({

            url: "/api/security-alerts",

            method: "GET",

            dataType: "json",

            data: {

                search: $("#searchAlerts").val(),

                device_id: $("#deviceFilter").val(),

                severity: $("#severityFilter").val(),

                page: currentPage

            }

        })

        .done(function (response) {

            if (!response.success) {

                showMessage(

                    "#securityTable",

                    10,

                    "Failed to load security alerts."

                );

                return;

            }

            totalPages = response.total_pages;

            if (currentPage > totalPages) {

                currentPage = totalPages;

                loadAlerts();

                return;

            }

            renderAlerts(response.alerts);

            updatePagination(response);

        })

        .fail(function (xhr, status) {

            if (status === "abort") {

                return;

            }

            showMessage(

                "#securityTable",

                10,

                "Unable to connect to the server."

            );

        });

    }


    // ==========================================
    // RENDER SECURITY ALERTS
    // ==========================================

    function renderAlerts(alerts) {

        $("#securityTable").empty();

        if (!alerts.length) {

            showMessage(

                "#securityTable",

                10,

                "No security alerts found."

            );

            return;

        }

        $.each(alerts, function (index, alert) {

            const row = $("<tr>");

            let suspension = "-";

            if (alert.access_status === "SUSPENDED") {

                suspension = alert.suspension_until

                    || "Indefinite";

            }

            row.append(

                createCell(alert.timestamp),

                createCell(alert.device_name),

                createCell(alert.ip_address),

                createCell(alert.role),

                createCell(alert.domain),

                createCell(
                    formatText(alert.threat_type)
                ),

                createBadge(alert.severity),

                createCell(alert.violation_count),

                createBadge(alert.access_status),

                createCell(suspension)

            );

            $("#securityTable").append(row);

        });

    }


    // ==========================================
    // LOAD VIOLATION HISTORY
    // ==========================================

    function loadViolations() {

        $.getJSON("/api/violations")

            .done(function (violations) {

                renderViolations(violations);

            })

            .fail(function () {

                showMessage(

                    "#violationTable",

                    7,

                    "Failed to load violation history."

                );

            });

    }


    // ==========================================
    // RENDER VIOLATION HISTORY
    // ==========================================

    function renderViolations(violations) {

        $("#violationTable").empty();

        if (!violations.length) {

            showMessage(

                "#violationTable",

                7,

                "No violations recorded."

            );

            return;

        }

        $.each(violations, function (index, violation) {

            const row = $("<tr>");

            row.append(

                createCell(

                    formatUtcTimestamp(
                        violation.created_at
                    )

                ),

                createCell(
                    violation.device_name
                ),

                createCell(
                    violation.ip_address
                ),

                createCell(
                    violation.domain
                ),

                createCell(
                    violation.category
                ),

                createCell(

                    formatText(
                        violation.violation_type
                    )

                ),

                createBadge(
                    violation.action_taken
                )

            );

            $("#violationTable").append(row);

        });

    }


    // ==========================================
    // PAGINATION
    // ==========================================

    function updatePagination(response) {

        $("#resultInfo").text(

            response.total + " records"

        );

        $("#pageInfo").text(

            "Page " +

            currentPage +

            " of " +

            totalPages

        );

        $("#previousPage").prop(

            "disabled",

            currentPage <= 1

        );

        $("#nextPage").prop(

            "disabled",

            currentPage >= totalPages

        );

    }


    // ==========================================
    // SEARCH EVENT
    // ==========================================

    $("#searchAlerts").on("input", function () {

        clearTimeout(searchTimer);

        searchTimer = setTimeout(function () {

            currentPage = 1;

            loadAlerts();

        }, 350);

    });


    // ==========================================
    // FILTER EVENTS
    // ==========================================

    $("#deviceFilter, #severityFilter")

        .on("change", function () {

            currentPage = 1;

            loadAlerts();

        });


    // ==========================================
    // RESET FILTERS
    // ==========================================

    $("#resetFilters").on("click", function () {

        clearTimeout(searchTimer);

        $("#searchAlerts").val("");

        $("#deviceFilter").val("");

        $("#severityFilter").val("");

        currentPage = 1;

        loadAlerts();

    });


    // ==========================================
    // PREVIOUS PAGE
    // ==========================================

    $("#previousPage").on("click", function () {

        if (currentPage > 1) {

            currentPage--;

            loadAlerts();

        }

    });


    // ==========================================
    // NEXT PAGE
    // ==========================================

    $("#nextPage").on("click", function () {

        if (currentPage < totalPages) {

            currentPage++;

            loadAlerts();

        }

    });


    // ==========================================
    // REFRESH ALL DATA
    // ==========================================

    function refreshAll() {

        loadStatistics();

        loadDevices();

        loadAlerts();

        loadViolations();

    }


    // ==========================================
    // MANUAL REFRESH
    // ==========================================

    $("#refreshAlerts").on("click", function () {

        refreshAll();

    });


    // ==========================================
    // INITIAL LOAD
    // ==========================================

    refreshAll();


    // ==========================================
    // AUTOMATIC REFRESH
    // ==========================================

    setInterval(function () {

        if (document.hidden) {

            return;

        }

        loadStatistics();

        loadViolations();

        if (

            currentPage === 1 &&

            !$("#searchAlerts").val() &&

            !$("#searchAlerts").is(":focus")

        ) {

            loadAlerts();

        }

    }, 10000);

});