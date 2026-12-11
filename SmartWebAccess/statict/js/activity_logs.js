$(document).ready(function () {

    let currentPage = 1;
    let totalPages = 1;
    let searchTimer;
    let activeRequest = null;

    // ==========================================
    // STATISTICS
    // ==========================================

    function loadStatistics() {

        $.getJSON("/api/activity-statistics")

            .done(function (data) {

                $("#totalRequests").text(
                    data.total
                );

                $("#allowedRequests").text(
                    data.allowed
                );

                $("#blockedRequests").text(
                    data.blocked
                );

                $("#warningRequests").text(
                    data.warnings
                );

            })

            .fail(function () {

                console.error(
                    "Failed to load activity statistics."
                );

            });

    }


    // ==========================================
    // DEVICE FILTER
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
    // EMPTY TABLE
    // ==========================================

    function showMessage(message) {

        $("#activityTable").empty();

        $("<tr>")

            .append(

                $("<td>")

                    .attr("colspan", 8)

                    .addClass("empty-state")

                    .text(message)

            )

            .appendTo("#activityTable");

    }


    // ==========================================
    // LOAD ACTIVITY LOGS
    // ==========================================

    function loadLogs() {

        if (activeRequest) {

            activeRequest.abort();

        }

        const filters = {

            search: $("#searchLogs").val(),

            device_id: $("#deviceFilter").val(),

            action: $("#actionFilter").val(),

            page: currentPage

        };

        activeRequest = $.ajax({

            url: "/api/activity-logs",

            method: "GET",

            dataType: "json",

            data: filters

        })

        .done(function (response) {

            if (!response.success) {

                showMessage(
                    "Failed to load activity logs."
                );

                return;

            }

            totalPages = response.total_pages;

            if (currentPage > totalPages) {

                currentPage = totalPages;

                loadLogs();

                return;

            }

            renderLogs(response.logs);

            updatePagination(response);

        })

        .fail(function (xhr, status) {

            if (status === "abort") {

                return;

            }

            showMessage(
                "Unable to connect to the server."
            );

        });

    }


    // ==========================================
    // RENDER TABLE
    // ==========================================

    function renderLogs(logs) {

        $("#activityTable").empty();

        if (!logs.length) {

            showMessage(
                "No activity records found."
            );

            return;

        }

        $.each(logs, function (index, log) {

            const row = $("<tr>");

            $("<td>")

                .text(log.timestamp || "-")

                .appendTo(row);

            $("<td>")

                .text(log.device_name || "-")

                .appendTo(row);

            $("<td>")

                .text(log.ip_address || "-")

                .appendTo(row);

            $("<td>")

                .text(log.role || "-")

                .appendTo(row);

            $("<td>")

                .text(log.domain || "-")

                .appendTo(row);

            $("<td>")

                .text(log.category || "Other")

                .appendTo(row);


            const badge = $("<span>")

                .addClass("activity-badge")

                .addClass(
                    String(log.action || "")
                        .toLowerCase()
                )

                .text(log.action || "-");

            $("<td>")

                .append(badge)

                .appendTo(row);

            $("<td>")

                .text(log.reason || "-")

                .appendTo(row);

            $("#activityTable").append(row);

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

    $("#searchLogs").on("input", function () {

        clearTimeout(searchTimer);

        searchTimer = setTimeout(function () {

            currentPage = 1;

            loadLogs();

        }, 350);

    });


    // ==========================================
    // FILTER EVENTS
    // ==========================================

    $("#deviceFilter, #actionFilter")

        .on("change", function () {

            currentPage = 1;

            loadLogs();

        });


    // ==========================================
    // RESET FILTERS
    // ==========================================

    $("#resetFilters").on("click", function () {

        clearTimeout(searchTimer);

        $("#searchLogs").val("");

        $("#deviceFilter").val("");

        $("#actionFilter").val("");

        currentPage = 1;

        loadLogs();

    });


    // ==========================================
    // PREVIOUS PAGE
    // ==========================================

    $("#previousPage").on("click", function () {

        if (currentPage > 1) {

            currentPage--;

            loadLogs();

        }

    });


    // ==========================================
    // NEXT PAGE
    // ==========================================

    $("#nextPage").on("click", function () {

        if (currentPage < totalPages) {

            currentPage++;

            loadLogs();

        }

    });


    // ==========================================
    // MANUAL REFRESH
    // ==========================================

    $("#refreshLogs").on("click", function () {

        loadStatistics();

        loadDevices();

        loadLogs();

    });


    // ==========================================
    // INITIAL LOAD
    // ==========================================

    loadStatistics();

    loadDevices();

    loadLogs();


    // ==========================================
    // AUTOMATIC REFRESH
    // ==========================================

    setInterval(function () {

        if (document.hidden) {

            return;

        }

        loadStatistics();

        if (

            currentPage === 1 &&

            !$("#searchLogs").val() &&

            !$("#searchLogs").is(":focus")

        ) {

            loadLogs();

        }

    }, 10000);

});