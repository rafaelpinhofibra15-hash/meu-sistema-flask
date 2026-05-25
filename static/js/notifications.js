// Função para exibir notificações
function showNotification(type, title, message, timer = 5000) {
    const Toast = Swal.mixin({
        toast: true,
        position: 'top-end',
        showConfirmButton: false,
        timer: timer,
        timerProgressBar: true,
        didOpen: (toast) => {
            toast.addEventListener('mouseenter', Swal.stopTimer);
            toast.addEventListener('mouseleave', Swal.resumeTimer);
        }
    });

    Toast.fire({
        icon: type,
        title: title,
        text: message
    });
}

// Função para processar as mensagens flash do Flask
function processFlashMessages() {
    {% with messages = get_flashed_messages(with_categories=true) %}
        {% if messages %}
            {% for category, message in messages %}
                let type = 'info';
                
                // Mapeia as categorias do Flask para os tipos do SweetAlert2
                if (category === 'success') {
                    type = 'success';
                } else if (category === 'error') {
                    type = 'error';
                } else if (category === 'warning') {
                    type = 'warning';
                }
                
                showNotification(type, '', '{{ message }}');
            {% endfor %}
        {% endif %}
    {% endwith %}
}

// Processa as mensagens quando o documento estiver pronto
document.addEventListener('DOMContentLoaded', function() {
    processFlashMessages();
});
