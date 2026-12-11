$(document).ready(function () {

    let devices = [];

    let toastTimer;

    let activeRequest = null;

    let saving = false;


    // ==========================================
    // TOAST NOTIFICATION
    // ==========================================

    function showToast(message) {

        clearTimeout(toastTimer);

        $("#toast")

            .stop(true, true)

            .text(message)

            .css({

                display: "block",

                visibility: "visible",

                opacity: "1"

            })

            .addClass("show");

        toastTimer = setTimeout(function () {

            $("#toast")

                .removeClass("show")

                .hide();

        }, 3000);

    }


    // ==========================================
    // ERROR HANDLER
    // ==========================================

    function showError(xhr) {

        const message =

            xhr.responseJSON?.message ||

            "Unable to complete the request.";

        showToast(message);

    }


    // ==========================================
    // FORMAT DATA USAGE
    // ==========================================

    function formatBytes(bytes) {

        bytes = Number(bytes) || 0;

        if (bytes >= 1000000000) {

            return (

                bytes / 1000000000

            ).toFixed(2) + " GB";

        }

        if (bytes >= 1000000) {

            return (

                bytes / 1000000

            ).toFixed(2) + " MB";

        }

        if (bytes >= 1000) {

            return (

                bytes / 1000

            ).toFixed(2) + " KB";

        }

        return bytes + " B";

    }


    // ==========================================
    // FORMAT BANDWIDTH LIMIT
    // ==========================================

    function formatLimit(limit) {

        limit = Number(limit) || 0;

        if (limit === 0) {

            return "Unlimited";

        }

        return limit + " Mbps";

    }


    // ==========================================
    // CREATE STATUS BADGE
    // ==========================================

    function createBadge(value) {

        const status = String(value || "UNKNOWN");

        const colors = {

            ONLINE: "#4ade80",

            OFFLINE: "#f87171",

            UNKNOWN: "#94a3b8",

            LIMITED: "#facc15",

            UNLIMITED: "#4ade80"

        };

        return $("<span>")

            .addClass("activity-badge")

            .css({

                color: colors[status] || "#94a3b8"

            })

            .text(status);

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
    // EMPTY TABLE MESSAGE
    // ==========================================

    function showTableMessage(message) {

        $("#bandwidthTable").empty();

        $("<tr>")

            .append(

                $("<td>")

                    .attr("colspan", 9)

                    .addClass("empty-state")

                    .text(message)

            )

            .appendTo("#bandwidthTable");

    }


    // ==========================================
    // LOAD BANDWIDTH DATA
    // ==========================================

    function loadBandwidth() {

        if (activeRequest) {

            activeRequest.abort();

        }

        activeRequest = $.ajax({

            url: "/api/bandwidth",

            method: "GET",

            dataType: "json"

        })

        .done(function (response) {

            if (!response.success) {

                showTableMessage(

                    "Failed to load bandwidth settings."

                );

                return;

            }

            devices = response.devices || [];

            renderDevices();

            $("#lastUpdate").text(

                "Updated: " +

                new Date().toLocaleTimeString()

            );

        })

        .fail(function (xhr, status) {

            if (status === "abort") {

                return;

            }

            showTableMessage(

                "Unable to connect to the server."

            );

        });

    }


    // ==========================================
    // LOAD STATISTICS
    // ==========================================

    function loadStatistics() {

        $.getJSON("/api/bandwidth-statistics")

            .done(function (response) {

                $("#totalDevices").text(

                    response.total_devices

                );

                $("#limitedDevices").text(

                    response.limited_devices

                );

                $("#unlimitedDevices").text(

                    response.unlimited_devices

                );

                $("#totalUsage").text(

                    formatBytes(
                        response.total_used_bytes
                    )

                );

            })

            .fail(function () {

                console.error(

                    "Failed to load bandwidth statistics."

                );

            });

    }


    // ==========================================
    // FILTER DEVICES
    // ==========================================

    function getFilteredDevices() {

        const search = String(

            $("#searchDevices").val() || ""

        ).toLowerCase().trim();

        const bandwidthFilter =

            $("#bandwidthFilter").val();

        const statusFilter =

            $("#statusFilter").val();

        return devices.filter(function (device) {

            const searchable = [

                device.device_name,

                device.ip_address,

                device.mac_address,

                device.role

            ].join(" ").toLowerCase();

            const matchesSearch =

                searchable.includes(search);

            const matchesBandwidth =

                !bandwidthFilter ||

                device.bandwidth_status === bandwidthFilter;

            const matchesStatus =

                !statusFilter ||

                device.status === statusFilter;

            return (

                matchesSearch &&

                matchesBandwidth &&

                matchesStatus

            );

        });

    }


    // ==========================================
    // RENDER DEVICE TABLE
    // ==========================================

    function renderDevices() {

        const filtered = getFilteredDevices();

        $("#bandwidthTable").empty();

        $("#deviceCount").text(

            "Showing " +

            filtered.length +

            " of " +

            devices.length +

            " devices"

        );

        if (!filtered.length) {

            showTableMessage(

                "No devices found."

            );

            return;

        }

        $.each(filtered, function (_, device) {

            const manageButton = $("<button>")

                .addClass(

                    "activity-button manage-bandwidth"

                )

                .attr(

                    "data-id",

                    device.device_id

                )

                .text("Manage");


            const row = $("<tr>");

            row.append(

                createCell(device.device_name),

                createCell(device.ip_address),

                createCell(device.role),

                $("<td>").append(

                    createBadge(device.status)

                ),

                createCell(

                    formatLimit(
                        device.download_limit
                    )

                ),

                createCell(

                    formatLimit(
                        device.upload_limit
                    )

                ),

                createCell(

                    formatBytes(
                        device.used_bytes
                    )

                ),

                $("<td>").append(

                    createBadge(
                        device.bandwidth_status
                    )

                ),

                $("<td>").append(manageButton)

            );

            $("#bandwidthTable").append(row);

        });

    }


    // ==========================================
    // OPEN BANDWIDTH MODAL
    // ==========================================

    function openBandwidthModal(device) {

        $("#bandwidthDeviceId").val(

            device.device_id

        );

        $("#bandwidthDeviceName").val(

            device.device_name

        );

        $("#bandwidthDeviceIp").val(

            device.ip_address || "-"

        );

        $("#downloadLimit").val(

            device.download_limit || 0

        );

        $("#uploadLimit").val(

            device.upload_limit || 0

        );

        $("#bandwidthModal")

            .addClass("active show")

            .css("display", "flex");

    }


    // ==========================================
    // CLOSE MODAL
    // ==========================================

    function closeBandwidthModal() {

        if (saving) {

            return;

        }

        $("#bandwidthModal")

            .removeClass("active show")

            .hide();

    }


    // ==========================================
    // MANAGE BUTTON EVENT
    // ==========================================

    $(document).on(

        "click",

        ".manage-bandwidth",

        function () {

            const deviceId = Number(

                $(this).attr("data-id")

            );

            const device = devices.find(

                function (item) {

                    return (

                        item.device_id === deviceId

                    );

                }

            );

            if (device) {

                openBandwidthModal(device);

            }

        }

    );


    // ==========================================
    // QUICK CONFIGURATION
    // ==========================================

    $(".bandwidth-preset").on(

        "click",

        function () {

            $("#downloadLimit").val(

                $(this).attr("data-download")

            );

            $("#uploadLimit").val(

                $(this).attr("data-upload")

            );

        }

    );


    // ==========================================
    // CLOSE AND CANCEL EVENTS
    // ==========================================

    $("#closeBandwidth, #cancelBandwidth")

        .on(

            "click",

            closeBandwidthModal

        );


    // ==========================================
    // SAVE BANDWIDTH CONFIGURATION
    // ==========================================

    $("#bandwidthForm").on(

        "submit",

        function (event) {

            event.preventDefault();

            if (saving) {

                return;

            }

            const deviceId = Number(

                $("#bandwidthDeviceId").val()

            );

            const downloadValue =

                $("#downloadLimit").val();

            const uploadValue =

                $("#uploadLimit").val();

            const downloadLimit = Number(

                downloadValue

            );

            const uploadLimit = Number(

                uploadValue

            );


            if (

                downloadValue === "" ||

                uploadValue === "" ||

                !Number.isFinite(downloadLimit) ||

                !Number.isFinite(uploadLimit) ||

                downloadLimit < 0 ||

                uploadLimit < 0 ||

                downloadLimit > 10000 ||

                uploadLimit > 10000

            ) {

                showToast(

                    "Enter a valid bandwidth limit."

                );

                return;

            }

            saving = true;

            $("#saveBandwidth")

                .prop("disabled", true)

                .text("Saving...");


            $.ajax({

                url: "/api/bandwidth/" + deviceId,

                method: "PUT",

                contentType: "application/json",

                data: JSON.stringify({

                    download_limit: downloadLimit,

                    upload_limit: uploadLimit

                })

            })

            .done(function (response) {

                saving = false;

                if (!response.success) {

                    showToast(

                        response.message ||

                        "Failed to save configuration."

                    );

                    return;

                }

                closeBandwidthModal();

                showToast(response.message);

                refreshAll();

            })

            .fail(showError)

            .always(function () {

                saving = false;

                $("#saveBandwidth")

                    .prop("disabled", false)

                    .text("Save Configuration");

            });

        }

    );


    // ==========================================
    // SEARCH EVENT
    // ==========================================

    $("#searchDevices").on(

        "input",

        renderDevices

    );


    // ==========================================
    // FILTER EVENTS
    // ==========================================

    $("#bandwidthFilter, #statusFilter")

        .on(

            "change",

            renderDevices

        );


    // ==========================================
    // RESET FILTERS
    // ==========================================

    $("#resetFilters").on(

        "click",

        function () {

            $("#searchDevices").val("");

            $("#bandwidthFilter").val("");

            $("#statusFilter").val("");

            renderDevices();

        }

    );


    // ==========================================
    // REFRESH ALL DATA
    // ==========================================

    function refreshAll() {

        loadBandwidth();

        loadStatistics();

    }


    $("#refreshBandwidth").on(

        "click",

        refreshAll

    );


    // ==========================================
    // INITIALIZATION
    // ==========================================

    refreshAll();


    // ==========================================
    // AUTOMATIC REFRESH
    // ==========================================

    setInterval(function () {

        if (document.hidden || saving) {

            return;

        }

        refreshAll();

    }, 10000);

});