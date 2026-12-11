$(document).ready(function () {

    let devices = [];

    function notify(message) {
        $("#toast").stop(true, true)
            .text(message)
            .fadeIn(200);

        setTimeout(function () {
            $("#toast").fadeOut(200);
        }, 3000);
    }


    function loadDevices() {

        $.ajax({
            url: "/api/device-access",
            method: "GET",

            success: function (data) {

                devices = data;

                renderDevices(devices);

                $("#total-count").text(data.length);

                $("#allowed-count").text(
                    data.filter(d => d.access_status === "ALLOWED").length
                );

                $("#denied-count").text(
                    data.filter(d => d.access_status === "DENIED").length
                );

                $("#suspended-count").text(
                    data.filter(d => d.access_status === "SUSPENDED").length
                );

                $("#device-total").text(
                    "Showing " + data.length + " devices"
                );
            },

            error: function () {
                notify("Failed to load device permissions.");
            }
        });
    }


    function renderDevices(data) {

        $("#permission-table").empty();

        if (data.length === 0) {

            $("<tr>")
                .append(
                    $("<td>")
                        .attr("colspan", 6)
                        .addClass("empty-state")
                        .text("No registered devices.")
                )
                .appendTo("#permission-table");

            return;
        }

        $.each(data, function (index, device) {

            let row = $("<tr>");

            $("<td>").text(device.device_name).appendTo(row);
            $("<td>").text(device.ip_address).appendTo(row);
            $("<td>").text(device.mac_address).appendTo(row);
            $("<td>").text(device.role_name || "Unassigned").appendTo(row);

            let statusClass = {
                ALLOWED: "permission-allowed",
                DENIED: "permission-denied",
                PENDING: "permission-pending",
                SUSPENDED: "permission-suspended"
            }[device.access_status];

            let badge = $("<span>")
                .addClass("permission-badge")
                .addClass(statusClass)
                .text(device.access_status);

            $("<td>").append(badge).appendTo(row);

            let button = $("<button>")
                .addClass("manage-button")
                .attr("data-id", device.id)
                .text("Manage");

            $("<td>").append(button).appendTo(row);

            $("#permission-table").append(row);
        });
    }


    // SEARCH

    $("#device-search").on("input", function () {

        let keyword = $(this).val().toLowerCase();

        let filtered = devices.filter(function (device) {

            return [
                device.device_name,
                device.ip_address,
                device.mac_address,
                device.role_name
            ].join(" ").toLowerCase().includes(keyword);

        });

        renderDevices(filtered);
    });


    // OPEN MODAL

    $(document).on("click", ".manage-button", function () {

        let id = Number($(this).attr("data-id"));

        let device = devices.find(d => d.id === id);

        if (!device) return;

        $("#permission-device-id").val(device.id);
        $("#permission-device-name").val(device.device_name);
        $("#permission-device-role").val(device.role_name || "Unassigned");
        $("#permission-status").val(device.access_status);

        $("#permission-modal").css("display", "flex");
    });


    // CLOSE MODAL

    function closeModal() {
        $("#permission-modal").fadeOut(150);
    }

    $("#close-permission, #cancel-permission").on(
        "click",
        closeModal
    );

    $("#permission-modal").on("click", function (event) {
        if (event.target === this) {
            closeModal();
        }
    });


    // SAVE PERMISSION

    $("#permission-form").on("submit", function (event) {

        event.preventDefault();

        let id = $("#permission-device-id").val();

        let status = $("#permission-status").val();

        $(".save-button").prop("disabled", true);

        $.ajax({

            url: "/api/device-access/" + id,

            method: "PUT",

            contentType: "application/json",

            data: JSON.stringify({
                access_status: status
            }),

            success: function (response) {

                closeModal();

                notify(response.message);

                loadDevices();
            },

            error: function (xhr) {

                notify(
                    xhr.responseJSON?.message ||
                    "Failed to update permission."
                );
            },

            complete: function () {
                $(".save-button").prop("disabled", false);
            }

        });

    });


    $("#refresh-devices").on("click", loadDevices);

    loadDevices();

});